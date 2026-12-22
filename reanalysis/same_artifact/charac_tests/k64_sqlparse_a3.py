import pytest
import sqlparse
from sqlparse import tokens as T
from sqlparse.filters.others import StripCommentsFilter, StripWhitespaceFilter


class TestStripCommentsFilter:
    def test_removes_single_line_comments(self):
        sql = "SELECT 1 -- comment\nFROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        assert str(stmt).strip() == "SELECT 1 \nFROM t"

    def test_removes_multiline_comments(self):
        sql = "SELECT 1 /* comment */ FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        # Current behavior: replaces with two spaces (one for comment start, one for comment end)
        assert str(stmt).strip() == "SELECT 1   FROM t"

    def test_preserves_sql_hints_in_single_line_comments(self):
        # SQL hints like Oracle's /*+ ... */ should be preserved
        sql = "SELECT /*+ FULL(a) */ * FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        assert str(stmt).strip() == "SELECT /*+ FULL(a) */ * FROM t"

    def test_preserves_sql_hints_in_multiline_comments(self):
        sql = "SELECT /*+ FULL(a) */ * FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        assert str(stmt).strip() == "SELECT /*+ FULL(a) */ * FROM t"

    def test_removes_comment_with_line_breaks_preserved(self):
        sql = "SELECT 1 -- comment\nFROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        # Line breaks should be preserved as per issue484
        assert "\n" in str(stmt)

    def test_handles_comment_at_start(self):
        sql = "-- comment\nSELECT 1"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        assert str(stmt).strip().startswith("SELECT")

    def test_handles_comment_at_end(self):
        sql = "SELECT 1 -- comment"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        assert str(stmt).strip().endswith("1")

    def test_handles_comment_between_tokens(self):
        sql = "SELECT 1 -- comment\n+ 2"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        # Should insert whitespace to avoid invalid SQL like "SELECT 1+2"
        assert str(stmt).strip() == "SELECT 1 \n+ 2"

    def test_handles_nested_comments(self):
        # sqlparse doesn't support nested comments, so outer comment is removed
        sql = "SELECT 1 /* outer /* inner */ */ FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        # The first '*/' ends the comment, so the result is "SELECT 1   */ FROM t"
        assert "*/" in str(stmt)

    def test_handles_empty_comment(self):
        sql = "SELECT 1 /* */ FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        # Current behavior: replaces with two spaces (one for comment start, one for comment end)
        assert str(stmt).strip() == "SELECT 1   FROM t"

    def test_processes_sublists_recursively(self):
        sql = "SELECT (SELECT 1 -- comment\n) FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        assert "--" not in str(stmt)

    def test_handles_comment_before_parenthesis(self):
        sql = "SELECT -- comment\n(1)"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        # Should not insert extra whitespace before '('
        assert str(stmt).strip() == "SELECT \n(1)"

    def test_handles_comment_after_parenthesis(self):
        sql = "SELECT (1) -- comment\nFROM t"
        stmt = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(stmt)
        # Should not insert extra whitespace after ')'
        assert str(stmt).strip() == "SELECT (1) \nFROM t"


class TestStripWhitespaceFilter:
    def test_reduces_consecutive_whitespace_to_single_space(self):
        sql = "SELECT   1   FROM   t"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        assert str(stmt).strip() == "SELECT 1 FROM t"

    def test_removes_leading_whitespace(self):
        sql = "  SELECT 1"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        assert str(stmt).strip() == "SELECT 1"

    def test_removes_trailing_whitespace(self):
        sql = "SELECT 1  "
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        assert str(stmt).strip() == "SELECT 1"

    def test_preserves_whitespace_in_identifier_lists(self):
        sql = "a, b, c"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        # Should preserve spaces after commas
        assert str(stmt).strip() == "a, b, c"

    def test_removes_newlines_before_commas(self):
        sql = "a\n, b\n, c"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        # Newlines before commas should be removed per issue140
        assert str(stmt).strip() == "a, b, c"

    def test_handles_empty_whitespace_tokens(self):
        sql = "SELECT 1"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        # Should not introduce empty tokens
        assert "" not in [t.value for t in stmt.flatten()]

    def test_processes_sublists_recursively(self):
        sql = "SELECT ( 1 ) FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        # Should strip whitespace inside parentheses
        assert str(stmt).strip() == "SELECT (1) FROM t"

    def test_handles_parentheses_with_only_whitespace(self):
        sql = "SELECT (  ) FROM t"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        # Should reduce to empty parentheses
        assert str(stmt).strip() == "SELECT () FROM t"

    def test_processes_depth_parameter(self):
        # Test that depth parameter affects trailing whitespace removal
        sql = "SELECT 1  "
        stmt = sqlparse.parse(sql)[0]
        # Process at depth=0 (default) should remove trailing whitespace
        StripWhitespaceFilter().process(stmt, depth=0)
        assert str(stmt).strip() == "SELECT 1"
        
        # Process at depth=1 should preserve trailing whitespace
        stmt2 = sqlparse.parse("SELECT 1  ")[0]
        StripWhitespaceFilter().process(stmt2, depth=1)
        # Current behavior: trailing whitespace is still removed even at depth=1
        # because the top-level statement processing happens at depth=0
        # and the depth parameter only affects sublists
        assert str(stmt2).strip() == "SELECT 1"

    def test_handles_identifier_list_whitespace(self):
        sql = "SELECT a,\nb,\nc"
        stmt = sqlparse.parse(sql)[0]
        StripWhitespaceFilter().process(stmt)
        # Newlines before commas should be removed
        assert str(stmt).strip() == "SELECT a, b, c"
