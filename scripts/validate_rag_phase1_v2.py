"""
Phase 1: Corrected RAG Flow Validation
"""
import sys
import os
os.chdir('c:/Users/tkada/one/Desktop/AURA-Desk/backend')
sys.path.insert(0, '.')

from app.kb.retriever import KBRetriever

def main():
    print('='*70)
    print('PHASE 1: BASELINE RAG FLOW VALIDATION')
    print('='*70)
    print()

    r = KBRetriever()
    r.load_index()

    print(f'KB Index: {r.index.ntotal} vectors, {len(r.documents)} documents')
    print()

    # Test with high-match query
    query = 'Invoice shows wrong billing amount and charges are incorrect'
    results = r.search(query, 3)

    print('TEST: High-match query')
    print(f'  Query: {query}')
    print()
    for i, res in enumerate(results):
        print(f'  Result {i+1}: [{res.similarity_score:.3f}] {res.document.kb_id}')
        print(f'    Title: {res.document.title[:60]}')
        print()

    # Build KB context like LLM client does
    kb_results = [res.to_dict() for res in results]
    kb_context = '\n'.join([
        f"Solution {i+1} (ID: {r_item['kb_id']}): {r_item['problem'][:100]}..."
        for i, r_item in enumerate(kb_results)
    ])

    print('KB Context for LLM (sample):')
    print(kb_context[:400])
    print()

    # Validation
    print('='*70)
    print('VALIDATION CHECKS')
    print('='*70)
    checks = [
        ('Semantic search returns results', len(results) > 0),
        ('Top result has high similarity (>0.6)', results[0].similarity_score > 0.6),
        ('KB context contains kb_id', 'KB_' in kb_context),
        ('Multiple results for context', len(results) >= 3),
    ]

    all_pass = True
    for name, passed in checks:
        status = 'OK' if passed else 'FAIL'
        print(f'  [{status}] {name}')
        if not passed:
            all_pass = False

    print()
    if all_pass:
        print('PHASE 1 PASSED: RAG flow validated')
    else:
        print('PHASE 1 FAILED')
    
    return all_pass

if __name__ == '__main__':
    main()
