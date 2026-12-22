import pytest
import sqlparse
from sqlparse import tokens as T
from sqlparse.filters.others import StripCommentsFilter


class TestStripCommentsFilter:
    """Characterisation tests for StripCommentsFilter."""

    def test_basic_single_line_comment_removal(self):
        """Test that single-line comments are removed."""
        sql = "SELECT 1 -- comment"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1"

    def test_basic_multiline_comment_removal(self):
        """Test that multiline comments are removed."""
        sql = "SELECT 1 /* comment */"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1"

    def test_comment_at_start_of_statement(self):
        """Test comment at the beginning of a statement."""
        sql = "-- comment\nSELECT 1"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1"

    def test_comment_at_end_of_statement(self):
        """Test comment at the end of a statement."""
        sql = "SELECT 1 -- comment"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1"

    def test_multiple_comments_removal(self):
        """Test multiple comments are all removed."""
        sql = "-- first\nSELECT 1 -- second"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1"

    def test_multiline_comment_removal(self):
        """Test multiline comments are removed."""
        sql = "SELECT 1 /*\nmulti\nline\n*/ FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1   FROM t"

    def test_sql_hint_preserved(self):
        """Test that SQL hints (/*+ ... */) are preserved."""
        sql = "SELECT /*+ INDEX(t idx) */ * FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert "/*+ INDEX(t idx) */" in result

    def test_single_line_hint_preserved(self):
        """Test that single-line SQL hints are preserved."""
        sql = "SELECT --* hint * FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Single-line hints use --* prefix and end with space or *
        assert "--* hint *" in result

    def test_nested_comments_handling(self):
        """Test handling of nested comments."""
        sql = "SELECT 1 /* outer /* inner */ comment */"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Only the outer comment is removed, inner comment remains
        assert "SELECT 1" in result
        assert "comment */" in result

    def test_empty_comment_removal(self):
        """Test removal of empty comments."""
        sql = "SELECT 1 /* */ FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1   FROM t"

    def test_comment_between_tokens(self):
        """Test comment between two tokens."""
        sql = "SELECT 1 /* comment */ + 2"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1   + 2"

    def test_comment_before_parenthesis(self):
        """Test comment before opening parenthesis."""
        sql = "SELECT 1 /* comment */(2)"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1  (2)"

    def test_comment_after_parenthesis(self):
        """Test comment after closing parenthesis."""
        sql = "SELECT (1) /* comment */ + 2"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT (1)   + 2"

    def test_recursive_sublist_processing(self):
        """Test that comments in sublists (subqueries) are also processed."""
        sql = "SELECT (SELECT 1 -- comment) FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert "SELECT 1" in result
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

    def test_no_comments_unchanged(self):
        """Test that statements without comments remain essentially unchanged."""
        sql = "SELECT 1 FROM t"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1 FROM t"

    def test_comment_replacement_with_whitespace(self):
        """Test that comments are replaced with appropriate whitespace."""
        sql = "SELECT 1 /* comment */2"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        # Comment between tokens should be replaced with spaces
        assert result == "SELECT 1  2"

    def test_comment_before_keyword(self):
        """Test comment before a keyword."""
        sql = "SELECT 1 /* comment */ FROM"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT 1   FROM"

    def test_comment_after_keyword(self):
        """Test comment after a keyword."""
        sql = "SELECT /* comment */ 1"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT   1"

    def test_comment_in_where_clause(self):
        """Test comment in WHERE clause."""
        sql = "SELECT * FROM t WHERE id = 1 -- filter"
        parsed = sqlparse.parse(sql)[0]
        StripCommentsFilter().process(parsed)
        result = str(parsed).strip()
        assert result == "SELECT * FROM t WHERE id = 1"
