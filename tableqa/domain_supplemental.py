"""用原题包和追加的双人审核重建训练记录，不改写旧审核。"""

from copy import deepcopy

from .data import digest
from .domain_supervision import (CHECKS, METHOD, IsolationIndex, _build_approved_record,
                                 make_packet, replay_domains, require, verify_envelope)


def without_hash(value, key):
    return {name: item for name, item in value.items() if name != key}


def _positive(packet, payload, kind):
    """按审核时的对象重算指纹，拒绝把原审核移到修复链上。"""
    packet_hash = packet['packet_hash']
    if kind == 'original':
        return packet['payload']['positive'], packet_hash, None
    if kind == 'repair-v3':
        repair = payload['repair']
        chash = digest(dict(packet_hash=packet_hash, variant=payload['variant'], candidate=repair))
        return repair['joint'], chash, repair
    require(kind == 'repair-r4-r5', 'Unknown supplemental review type')
    candidate = payload['candidate']
    chash = digest(without_hash(candidate, 'candidate_hash'))
    require(candidate['packet_hash'] == packet_hash and candidate['candidate_hash'] == chash,
            'Repaired candidate fingerprint differs')
    return candidate['joint'], chash, candidate


def _reviewers(reviews):
    require(len(reviews) == 2, 'Two human reviews required')
    identities = []
    for review in reviews:
        reviewer = review.get('reviewer_id')
        require(review.get('reviewer_type') == 'human' and isinstance(reviewer, str) and bool(reviewer.strip()),
                'Identified human review required')
        identities.append(reviewer.strip())
    require(len(set(identities)) == 2, 'Reviews must use distinct reviewer identities')
    return identities


def build_supplemental_record(bundle, cfg, group, blocked_samples, *, wire_format='full-v1'):
    """重放实际获审的正负链，交给现有训练构造器生成目标。"""
    payload = bundle['payload']
    require(bundle['binding_hash'] == digest(payload), 'Supplemental review bundle changed')
    packet = payload['packet']
    original = packet['payload']
    sample = original['sample']
    phash = packet['packet_hash']
    require(sample['split'] == 'train' and sample['dataset'] == 'tabfact', 'Expected TabFact train source')
    require(phash == digest(original), 'Original packet fingerprint differs')
    original_ops = verify_envelope(sample, original['positive'])
    require(make_packet(sample, original_ops, original['conditions']) == packet, 'Noncanonical original packet')
    index = blocked_samples if isinstance(blocked_samples, IsolationIndex) else IsolationIndex(blocked_samples)
    require(bool(index) and sample['dataset'] in index.datasets, 'Explicit TabFact held-out registry required')
    index.check(sample)

    kind = payload['kind']
    positive, chash, repair = _positive(packet, payload, kind)
    negative = payload['negative']
    nhash = digest(without_hash(negative, 'negative_hash'))
    require(negative['negative_hash'] == nhash and negative['packet_hash'] == phash,
            'Negative source or fingerprint differs')
    if repair is not None:
        require(negative['candidate_hash'] == chash, 'Negative refers to a different repair')
    positive_reviews, negative_reviews = payload['positive_reviews'], payload['negative_reviews']
    require(set(_reviewers(positive_reviews)) == set(_reviewers(negative_reviews)), 'Reviewer identities differ between chains')
    for review in positive_reviews:
        key = 'packet_hash' if repair is None else 'candidate_hash'
        require(review.get(key) == chash, 'Positive review fingerprint differs')
        if 'packet_hash' in review:
            require(review['packet_hash'] == phash, 'Reviewer packet binding differs')
        checks = review.get('checks', {})
        require(set(checks) == set(CHECKS) and all(checks[name] is True for name in CHECKS), 'Positive review not fully passed')
    for review in negative_reviews:
        require(review.get('negative_hash') == nhash and review.get('negative_id') == negative['negative_id']
                and review.get('negative_invalid') is True, 'Matching invalid negative review required')
    for joint, expected in ((positive, repair), (negative['joint'], negative)):
        ops = verify_envelope(sample, joint)
        if expected is not None:
            _, state = replay_domains(sample, ops)
            require(state.view(sample['table']['headers']) == expected['evidence'], 'Reviewed evidence differs from replay')
    require(positive['operations'] != negative['joint']['operations'], 'Identical positive and negative operations')
    approved = dict(method=METHOD, sample=deepcopy(sample), packet_hash=phash,
                    review_hash=digest([positive_reviews, negative_reviews]), positive=deepcopy(positive),
                    negative_operations=deepcopy(negative['joint']['operations']), negative_hash=nhash,
                    conditions=deepcopy(original['conditions']), human_approved=True)
    return _build_approved_record(approved, {'supplemental': bundle}, cfg, group, wire_format)
