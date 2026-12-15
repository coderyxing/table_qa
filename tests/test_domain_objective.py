"""真实 Torch 张量/梯度验收；依赖缺失时明确跳过，不能当训练已验收。"""
import unittest
try:
    import torch
except ImportError:
    torch=None

from tableqa.domain_objective import contrastive_loss,component_loss,operation_score,episode_loss,encode_episode
from tableqa.domain_supervision import build_record
from tests.test_domain_supervision import fixture,OffsetTokenizer


@unittest.skipIf(torch is None,'Optional Torch runtime required')
class DomainObjectiveTests(unittest.TestCase):
    def test_pair_gradient_pushes_correct_direction(self):
        positive=torch.tensor(-2.,requires_grad=True);negative=torch.tensor(-1.,requires_grad=True)
        loss=contrastive_loss(positive,negative);loss.backward()
        self.assertLess(positive.grad.item(),0)
        self.assertGreater(negative.grad.item(),0)

    def test_prompt_and_nonoperation_do_not_affect_operation_score(self):
        _,_,packet,reviews,cfg=fixture();encoded=encode_episode(build_record(packet,reviews,cfg,'B3'),OffsetTokenizer())['positive']
        logits=torch.randn(1,len(encoded['labels']),32,requires_grad=True)
        before=operation_score(logits,encoded)
        changed=logits.detach().clone()
        for j in range(len(encoded['labels'])-1):
            if not encoded['score_mask'][j+1]:changed[0,j]=0
        self.assertAlmostEqual(before.item(),operation_score(changed,encoded).item(),places=6)
        components=component_loss(logits,encoded)
        sum(components.values()).backward()
        for j in range(len(encoded['labels'])-1):
            if encoded['labels'][j+1]==-100:self.assertEqual(logits.grad[0,j].abs().sum().item(),0)

    def test_tiny_model_all_groups_real_backward_and_optimizer_step(self):
        class Tiny(torch.nn.Module):
            def __init__(self):
                super().__init__();self.embedding=torch.nn.Embedding(32,8);self.head=torch.nn.Linear(8,32)
            def get_input_embeddings(self):return self.embedding
            def forward(self,input_ids,attention_mask):
                from types import SimpleNamespace
                return SimpleNamespace(logits=self.head(self.embedding(input_ids)))
        for group in ['B0','B1','B2','B3','B4']:
            _,_,packet,reviews,cfg=fixture();episode=encode_episode(build_record(packet,reviews,cfg,group),OffsetTokenizer())
            model=Tiny();optimizer=torch.optim.SGD(model.parameters(),lr=.01)
            initial=model.head.weight.detach().clone()
            loss,parts=episode_loss(model,episode);loss.backward();optimizer.step()
            self.assertTrue(torch.isfinite(loss))
            self.assertTrue(all(torch.isfinite(p).all() for p in model.parameters()))
            self.assertFalse(torch.equal(initial,model.head.weight))
            self.assertEqual('contrastive' in parts,group in {'B1','B3','B4'})

    def test_actual_trainer_accumulation_equals_full_episode_batch(self):
        import copy
        import tempfile
        from types import SimpleNamespace
        from transformers import TrainingArguments
        from tableqa.domain_training import trainer_class
        class Tiny(torch.nn.Module):
            def __init__(self):
                super().__init__();self.embedding=torch.nn.Embedding(32,5);self.head=torch.nn.Linear(5,32)
            def get_input_embeddings(self):return self.embedding
            def forward(self,input_ids,attention_mask):return SimpleNamespace(logits=self.head(self.embedding(input_ids)))
        _,_,packet,reviews,cfg=fixture();episode=encode_episode(build_record(packet,reviews,cfg,'B4'),OffsetTokenizer())
        torch.manual_seed(42);model=Tiny();reference=copy.deepcopy(model)
        with tempfile.TemporaryDirectory() as root:
            args=TrainingArguments(output_dir=root,use_cpu=True,per_device_train_batch_size=1,
                gradient_accumulation_steps=2,max_steps=1,optim='sgd',learning_rate=.1,
                lr_scheduler_type='constant',max_grad_norm=0,weight_decay=0,
                logging_strategy='no',disable_tqdm=True,report_to=[],save_strategy='no',remove_unused_columns=False)
            trainer=trainer_class()(model=model,args=args,train_dataset=[episode,episode],
                                    data_collator=lambda rows:{'episodes':rows})
            expected=trainer.compute_loss(reference,{'episodes':[episode,episode]});expected.backward()
            trainer.training_step(model,{'episodes':[episode]})
            trainer.training_step(model,{'episodes':[episode]})
            for actual,desired in zip(model.parameters(),reference.parameters()):
                self.assertTrue(torch.allclose(actual.grad,desired.grad,atol=1e-6,rtol=1e-5))
            self.assertEqual(sum(trainer.actual_exposure.values()),2)
            optimizer=torch.optim.SGD(reference.parameters(),lr=.1);optimizer.step()
            model.zero_grad();trainer.actual_exposure.clear();trainer.actual_tokens.clear()
            trainer.train()
            self.assertEqual(trainer.state.global_step,1)
            self.assertEqual(sum(trainer.actual_exposure.values()),2)
            for actual,desired in zip(model.parameters(),reference.parameters()):
                self.assertTrue(torch.allclose(actual,desired,atol=1e-6,rtol=1e-5))

    def test_process_weighted_component_normalization(self):
        import torch.nn.functional as F
        encoded={'labels':[-100,2,3,4], 'parts':[0,1,1,2], 'weights':[0,1,2,1]}
        logits=torch.tensor([[[0.,1.,2.,3.,4.],[0.,2.,1.,4.,3.],[1.,0.,4.,3.,2.],[0.,0.,0.,0.,0.]]])
        loss=component_loss(logits,encoded)
        ce=F.cross_entropy(logits[0,:-1],torch.tensor([2,3,4]),reduction='none')
        self.assertAlmostEqual(loss['operation'].item(),((ce[0]+2*ce[1])/3).item(),places=6)
        self.assertAlmostEqual(loss['domain'].item(),ce[2].item(),places=6)

    def test_reference_wire_real_backward_has_all_supervision_components(self):
        from types import SimpleNamespace
        from tableqa.domain_codec import VERSION
        class Tiny(torch.nn.Module):
            def __init__(self):
                super().__init__();self.embedding=torch.nn.Embedding(32,5);self.head=torch.nn.Linear(5,32)
            def get_input_embeddings(self):return self.embedding
            def forward(self,input_ids,attention_mask):return SimpleNamespace(logits=self.head(self.embedding(input_ids)))
        _,_,packet,reviews,cfg=fixture()
        episode=encode_episode(build_record(packet,reviews,cfg,'B4',wire_format=VERSION),OffsetTokenizer())
        model=Tiny();loss,parts=episode_loss(model,episode)
        self.assertEqual(set(parts),{'operation','domain','witness','answer','contrastive'})
        loss.backward()
        self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()))


if __name__=='__main__':unittest.main()
