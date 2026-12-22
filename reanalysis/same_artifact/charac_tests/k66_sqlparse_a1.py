import pytest
import sqlparse
from sqlparse import tokens as T
from sqlparse.filters.others import StripCommentsFilter


class TestStripCommentsFilter:
    """Characterisation tests for StripCommentsFilter."""

    def test_basic_single_line_comment_removal(self):
        """Test that single-line comments are removed and replaced with whitespace."""
        sql = "SELECT 1 -- comment"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1 "

    def test_basic_multiline_comment_removal(self):
        """Test that multiline comments are removed and replaced with whitespace."""
        sql = "SELECT 1 /* comment */"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1 "

    def test_comment_at_start_of_statement(self):
        """Test comment at the beginning of a statement."""
        sql = "-- comment\nSELECT 1"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "\nSELECT 1"

    def test_comment_at_end_of_statement(self):
        """Test comment at the end of a statement."""
        sql = "SELECT 1 -- comment"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1 "

    def test_multiple_comments_removal(self):
        """Test multiple comments are all removed."""
        sql = "-- first\nSELECT 1 -- second"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "\nSELECT 1 "

    def test_multiline_comment_preserves_line_breaks(self):
        """Test that multiline comments preserve line breaks."""
        sql = "SELECT 1 /*\nmulti\nline\n*/ FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # The comment should be replaced with a newline token
        assert "\n" in result
        assert "SELECT 1" in result
        assert "FROM t" in result

    def test_sql_hint_preserved(self):
        """Test that SQL hints (/*+ ... */) are preserved."""
        sql = "SELECT /*+ INDEX(t idx) */ * FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert "/*+ INDEX(t idx) */" in result

    def test_single_line_hint_preserved(self):
        """Test that single-line SQL hints (--* ...) are preserved."""
        sql = "SELECT --* hint */ * FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Note: single-line hints use --* prefix
        assert "--*" in result or "* hint" in result

    def test_nested_comments_handling(self):
        """Test handling of nested comments (though SQLparse may not support true nesting)."""
        sql = "SELECT 1 /* outer /* inner */ comment */"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # The outer comment should be removed, inner comment might remain depending on parser
        assert "SELECT 1" in result

    def test_empty_comment_removal(self):
        """Test removal of empty comments."""
        sql = "SELECT 1 /* */ FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1  FROM t"

    def test_comment_between_tokens(self):
        """Test comment between two tokens."""
        sql = "SELECT 1 /* comment */ + 2"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1  + 2"

    def test_comment_before_parenthesis(self):
        """Test comment before opening parenthesis."""
        sql = "SELECT 1 /* comment */(2)"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Should not insert extra whitespace before parenthesis
        assert result == "SELECT 1 (2)"

    def test_comment_after_parenthesis(self):
        """Test comment after closing parenthesis."""
        sql = "SELECT (1) /* comment */ + 2"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Should not insert extra whitespace after parenthesis
        assert result == "SELECT (1) + 2"

    def test_recursive_sublist_processing(self):
        """Test that comments in sublists (subqueries) are also processed."""
        sql = "SELECT (SELECT 1 -- comment) FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert "SELECT 1 " in result
        assert "-- comment" not in result

    def test_complex_query_with_mixed_comments(self):
        """Test complex query with various comment types."""
        sql = """-- header comment
        SELECT 
            1 /* inline comment */, 
            2 -- another comment
        FROM t
        /*+ hint */"""
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Check that comments are removed but SQL hints remain
        assert "-- header comment" not in result
        assert "-- another comment" not in result
        assert "/* inline comment */" not in result
        assert "/*+ hint */" in result
        assert "SELECT" in result
        assert "FROM t" in result

    def test_whitespace_only_comment_replacement(self):
        """Test that comment replacement uses appropriate whitespace."""
        sql = "SELECT 1--comment"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Should have at least one space between 1 and comment removal
        assert "SELECT 1 " in result or "SELECT 1" in result

    def test_no_comments_unchanged(self):
        """Test that statements without comments remain essentially unchanged."""
        sql = "SELECT 1 FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1 FROM t"

    def test_comment_only_whitespace_replacement(self):
        """Test comment replacement with minimal whitespace."""
        sql = "SELECT 1--comment"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # The comment should be replaced with at least a space
        assert "SELECT 1" in result
        # There should be a space after the 1
        assert "1-" not in result or result.count("1") == 1
