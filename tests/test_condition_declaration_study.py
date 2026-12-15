"""独立重放拒绝错误输入、解码文本、计数及合成后端冒充真实生成。"""
from copy import deepcopy
import unittest
from scripts.run_condition_declaration_study import verify_response


class TokenizerFixture:
    def apply_chat_template(self,*args,**kwargs): return [1,2]
    def decode(self,ids,**kwargs): return '{}overhang' if ids==[3,4] else 'changed'


class ResponseAuditTests(unittest.TestCase):
    def test_actual_input_output_and_backend_tampering(self):
        tok=TokenizerFixture();req={'messages':[{'role':'user','content':'synthetic'}]}
        budget={'input_token_ids':[1,2]}
        response={'backend':'local','input_token_ids':[1,2],'output_token_ids':[3,4],
                  'raw_text':'{}overhang','text':'{}','input_tokens':2,'output_tokens':2}
        verify_response(tok,req,budget,response)
        for key,value in [('backend','replay'),('input_token_ids',[9,2]),('output_token_ids',[9]),
                          ('raw_text','changed'),('text','{}overhang'),('input_tokens',3),('output_tokens',3)]:
            altered=deepcopy(response);altered[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):verify_response(tok,req,budget,altered)
