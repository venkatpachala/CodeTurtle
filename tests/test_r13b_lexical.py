"""Bounded lexical ranking over pinned source fixtures."""

import pytest

from tests.test_context_questions import setup_case


@pytest.mark.parametrize('limit', [1, 3, 5, 8])
def test_call_site_ranks_above_repeated_comments_and_deduplicates_operation(tmp_path, limit):
    client = '''from app import render
# render text
# render text
# render text
# render text
# render text
def use():
    a = render(1)
    return render(a)
def other():
    return render(2)
'''
    _, _, _, tools, _ = setup_case(tmp_path, extras={'client.py': client})
    index = tools.impact._lexical_index('head')
    index.matches_per_file = limit
    hits = [hit['line'] for hit in index.search('render')['matches'] if hit['path'] == 'client.py']
    assert hits[0] == 8
    if limit > 1:
        assert hits[1] == 11
    assert len(hits) <= limit


def test_nested_operations_keep_distinct_match_priority(tmp_path):
    client = ('from app import render\ndef outer():\n'
              '    def first():\n        render(1)\n        render(2)\n'
              '    def second():\n        render(3)\n    return first, second\n')
    _, _, _, tools, _ = setup_case(tmp_path, extras={'client.py': client})
    index = tools.impact._lexical_index('head')
    index.matches_per_file = 3
    hits = [hit['line'] for hit in index.search('render')['matches'] if hit['path'] == 'client.py']
    assert hits[:2] == [4, 7]
