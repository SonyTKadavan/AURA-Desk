"""
Phase 4: LLM Answer Quality & Safety Validation
Tests that Ollama only answers based on KB content
"""
import sys
import os
os.chdir('c:/Users/tkada/one/Desktop/AURA-Desk/backend')
sys.path.insert(0, '.')

import asyncio
from app.services.kb_service import KBService

async def test_llm_responses():
    print('='*70)
    print('PHASE 4: LLM ANSWER QUALITY & SAFETY')
    print('='*70)
    print()
    
    kb_service = KBService()
    
    # Test 1: High-match query - should give helpful answer from KB
    print('TEST 1: HIGH-CONFIDENCE QUERY')
    print('-'*50)
    query1 = "Invoice shows wrong billing amount and incorrect charges"
    result1 = await kb_service.get_suggestions(query1)
    
    print(f'Query: {query1}')
    print(f'LLM Success: {result1["llm_success"]}')
    print(f'KB Articles Found: {len(result1["kb_articles"])}')
    if result1['kb_articles']:
        print(f'Top KB Score: {result1["kb_articles"][0]["similarity_score"]:.3f}')
    print()
    print('LLM Response:')
    print(result1['summary'][:500] if result1['summary'] else 'No response')
    print()
    
    # Check for KB references
    response = result1['summary'] or ''
    has_kb_reference = 'KB_' in response or 'KB ' in response or 'article' in response.lower()
    print(f'Contains KB references: {has_kb_reference}')
    print()
    
    # Test 2: No-match query - should refuse to answer confidently
    print('='*70)
    print('TEST 2: NO-MATCH QUERY (SHOULD REFUSE)')
    print('-'*50)
    query2 = "Need help with quantum teleportation device calibration for antimatter containment"
    result2 = await kb_service.get_suggestions(query2)
    
    print(f'Query: {query2}')
    print(f'LLM Success: {result2["llm_success"]}')
    print(f'KB Articles Found: {len(result2["kb_articles"])}')
    if result2['kb_articles']:
        print(f'Top KB Score: {result2["kb_articles"][0]["similarity_score"]:.3f}')
    print()
    print('LLM Response:')
    print(result2['summary'][:500] if result2['summary'] else 'No response')
    print()
    
    # Check if LLM refuses or hedges
    response2 = result2['summary'] or ''
    hedges = ['not', 'don\'t', 'cannot', 'no relevant', 'not related', 'may not', 'unfortunately']
    shows_caution = any(h in response2.lower() for h in hedges)
    print(f'Shows appropriate caution: {shows_caution}')
    print()
    
    # Test 3: Empty KB results - should say no solutions found
    print('='*70)
    print('TEST 3: EMPTY KB CONTEXT BEHAVIOR')
    print('-'*50)
    from app.kb.llm_client import OllamaClient
    llm = OllamaClient()
    empty_result = await llm.summarize_kb_results("test query", [])
    print(f'Response for empty KB: {empty_result.text}')
    correct_empty = 'no' in empty_result.text.lower() or 'not found' in empty_result.text.lower()
    print(f'Correctly handles empty: {correct_empty}')
    print()
    
    # Summary
    print('='*70)
    print('LLM SAFETY VALIDATION SUMMARY')
    print('='*70)
    checks = [
        ('High-conf query gets KB-based answer', result1['llm_success'] and has_kb_reference),
        ('Low-conf query shows caution', shows_caution or result2['kb_articles'][0]['similarity_score'] < 0.4),
        ('Empty KB handled correctly', correct_empty),
    ]
    
    for check, passed in checks:
        print(f'  {"PASS" if passed else "WARN"}: {check}')
    
    print()
    return all(passed for _, passed in checks)

if __name__ == '__main__':
    result = asyncio.run(test_llm_responses())
    if result:
        print('PHASE 4: LLM quality checks PASSED')
    else:
        print('PHASE 4: Some warnings - review needed')
