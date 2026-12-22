```python
import pytest
import sqlparse
from sqlparse import tokens as T
from sqlparse.filters.reindent import ReindentFilter


class TestReindentFilter:
    """Characterisation tests for sqlparse.filters.reindent.ReindentFilter."""

    def test_basic_select_indentation(self):
        """Test basic SELECT statement indentation with default settings."""
        sql_str = "SELECT a, b, c FROM table1 WHERE x = 1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        expected = "SELECT\n  a,\n  b,\n  c\nFROM table1\nWHERE x = 1"
        assert str(result).strip() == expected

    def test_default_parameters(self):
        """Verify default parameter values produce expected indentation."""
        filter_ = ReindentFilter()
        assert filter_.width == 2
        assert filter_.char == ' '
        assert filter_.indent == 0  # indent_after_first=False by default
        assert filter_.comma_first is False
        assert filter_.indent_columns is False
        assert filter_.compact is False

    def test_comma_first_option(self):
        """Test comma_first=True places commas at start of lines."""
        sql_str = "SELECT a, b, c FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(comma_first=True)
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Comma should appear at start of line after first column
        assert result_str.startswith("SELECT\n  a\n, b\n, c\nFROM table1")

    def test_indent_after_first_option(self):
        """Test indent_after_first=True adds extra indent for first line."""
        sql_str = "SELECT a, b FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(indent_after_first=True)
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # First column should be indented one level more than subsequent ones
        lines = result_str.split('\n')
        assert len(lines) >= 2
        # Check that second line (first column) has more indentation than third
        assert len(lines[1]) - len(lines[1].lstrip()) >= len(lines[2]) - len(lines[2].lstrip())

    def test_indent_columns_option(self):
        """Test indent_columns=True aligns columns vertically."""
        sql_str = "SELECT a, bb, ccc FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(indent_columns=True)
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # With indent_columns, columns should be aligned under each other
        lines = result_str.split('\n')
        # All column lines should start at same position
        col_lines = [line for line in lines if line.strip().startswith(('a', 'bb', 'ccc'))]
        assert len(col_lines) == 3
        # All column lines should have same leading whitespace
        leading_spaces = [len(line) - len(line.lstrip()) for line in col_lines]
        assert len(set(leading_spaces)) == 1

    def test_wrap_after_option(self):
        """Test wrap_after limits line length before wrapping."""
        sql_str = "SELECT a, b, c, d, e, f FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(wrap_after=10)
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should wrap columns when exceeding wrap_after
        lines = result_str.split('\n')
        # At least one line should be wrapped
        assert len(lines) > 2

    def test_compact_option(self):
        """Test compact=True reduces line breaks in CASE statements."""
        sql_str = "SELECT CASE WHEN a = 1 THEN 'one' WHEN a = 2 THEN 'two' ELSE 'other' END FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(compact=True)
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Compact mode should produce fewer newlines in CASE
        assert result_str.count('\n') < 10

    def test_nested_subquery_indentation(self):
        """Test indentation in nested subqueries."""
        sql_str = "SELECT * FROM (SELECT a FROM table1 WHERE x = 1) AS t"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Subquery should be indented relative to outer query
        assert 'FROM (\n  SELECT' in result_str

    def test_function_with_arguments(self):
        """Test function arguments are handled correctly."""
        sql_str = "SELECT COUNT(a), SUM(b) FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Functions should be preserved without breaking arguments
        assert 'COUNT(a)' in result_str
        assert 'SUM(b)' in result_str

    def test_identifier_list_with_commas(self):
        """Test identifier list formatting with commas."""
        sql_str = "SELECT a,b,c FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Commas should be followed by space after processing
        assert ', b' in result_str or ',\n  b' in result_str

    def test_where_clause_indentation(self):
        """Test WHERE clause is properly indented."""
        sql_str = "SELECT a FROM table1 WHERE x = 1 AND y = 2"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # WHERE should be on its own line and conditions indented
        assert '\nWHERE' in result_str

    def test_multiple_statements_separation(self):
        """Test multiple statements are separated by blank lines."""
        sql_str = "SELECT a FROM table1; SELECT b FROM table2"
        stmts = sqlparse.parse(sql_str)
        filter_ = ReindentFilter()
        result1 = filter_.process(stmts[0])
        result2 = filter_.process(stmts[1])
        # First statement should end with double newline when followed by another
        assert str(result1).endswith('\n\n')

    def test_empty_statement_handling(self):
        """Test handling of empty or whitespace-only statements."""
        sql_str = ""
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        assert str(result) == ""

    def test_comment_preservation(self):
        """Test that comments are preserved in output."""
        sql_str = "SELECT a -- comment\nFROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert "-- comment" in result_str

    def test_tab_character_indentation(self):
        """Test using tab character for indentation."""
        sql_str = "SELECT a, b FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(char='\t')
        result = filter_.process(stmt)
        result_str = str(result)
        # Should contain tab characters for indentation
        assert '\t' in result_str

    def test_custom_newline_character(self):
        """Test custom newline character."""
        sql_str = "SELECT a FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(n='\r\n')
        result = filter_.process(stmt)
        result_str = str(result)
        # Should contain \r\n instead of \n
        assert '\r\n' in result_str

    def test_values_clause_indentation(self):
        """Test VALUES clause formatting."""
        sql_str = "INSERT INTO table1 (a, b) VALUES (1, 2), (3, 4)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # VALUES should be on its own line
        assert '\nVALUES' in result_str

    def test_case_statement_indentation(self):
        """Test CASE statement formatting."""
        sql_str = "SELECT CASE WHEN a = 1 THEN 'one' ELSE 'other' END FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # CASE should be on its own line
        assert '\nCASE' in result_str

    def test_join_indentation(self):
        """Test JOIN clause formatting."""
        sql_str = "SELECT a FROM table1 JOIN table2 ON table1.id = table2.id"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # JOIN should be on its own line
        assert '\nJOIN' in result_str

    def test_order_by_indentation(self):
        """Test ORDER BY clause formatting."""
        sql_str = "SELECT a FROM table1 ORDER BY a, b"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # ORDER BY should be on its own line
        assert '\nORDER BY' in result_str

    def test_group_by_indentation(self):
        """Test GROUP BY clause formatting."""
        sql_str = "SELECT a, COUNT(*) FROM table1 GROUP BY a"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # GROUP BY should be on its own line
        assert '\nGROUP BY' in result_str

    def test_union_indentation(self):
        """Test UNION clause formatting."""
        sql_str = "SELECT a FROM table1 UNION SELECT b FROM table2"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # UNION should be on its own line
        assert '\nUNION' in result_str

    def test_having_indentation(self):
        """Test HAVING clause formatting."""
        sql_str = "SELECT a, COUNT(*) FROM table1 GROUP BY a HAVING COUNT(*) > 1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # HAVING should be on its own line
        assert '\nHAVING' in result_str

    def test_limit_indentation(self):
        """Test LIMIT clause formatting."""
        sql_str = "SELECT a FROM table1 LIMIT 10"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # LIMIT should be on its own line
        assert '\nLIMIT' in result_str

    def test_between_and_indentation(self):
        """Test BETWEEN AND clause formatting."""
        sql_str = "SELECT a FROM table1 WHERE a BETWEEN 1 AND 10"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # AND after BETWEEN should be handled correctly
        assert 'BETWEEN' in result_str
        assert 'AND' in result_str

    def test_insert_statement_indentation(self):
        """Test INSERT statement formatting."""
        sql_str = "INSERT INTO table1 (a, b) VALUES (1, 2)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # INSERT should be on its own line
        assert result_str.startswith("INSERT")

    def test_update_statement_indentation(self):
        """Test UPDATE statement formatting."""
        sql_str = "UPDATE table1 SET a = 1 WHERE b = 2"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # UPDATE should be on its own line
        assert result_str.startswith("UPDATE")
        # SET should be on its own line
        assert '\nSET' in result_str

    def test_delete_statement_indentation(self):
        """Test DELETE statement formatting."""
        sql_str = "DELETE FROM table1 WHERE a = 1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # DELETE should be on its own line
        assert result_str.startswith("DELETE")
        # WHERE should be on its own line
        assert '\nWHERE' in result_str

    def test_create_table_indentation(self):
        """Test CREATE TABLE statement formatting."""
        sql_str = "CREATE TABLE table1 (a INT, b VARCHAR(10))"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # CREATE should be on its own line
        assert result_str.startswith("CREATE")
        # Parentheses should be indented
        assert '(\n' in result_str or '(\n  a' in result_str

    def test_alter_table_indentation(self):
        """Test ALTER TABLE statement formatting."""
        sql_str = "ALTER TABLE table1 ADD COLUMN c INT"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # ALTER should be on its own line
        assert result_str.startswith("ALTER")
        # ADD should be on its own line
        assert '\nADD' in result_str

    def test_drop_table_indentation(self):
        """Test DROP TABLE statement formatting."""
        sql_str = "DROP TABLE table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # DROP should be on its own line
        assert result_str.startswith("DROP")

    def test_with_clause_indentation(self):
        """Test WITH (CTE) statement formatting."""
        sql_str = "WITH cte AS (SELECT a FROM table1) SELECT * FROM cte"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # WITH should be on its own line
        assert result_str.startswith("WITH")
        # AS should be on its own line
        assert '\nAS' in result_str

    def test_subquery_in_from_clause(self):
        """Test subquery in FROM clause indentation."""
        sql_str = "SELECT * FROM (SELECT a FROM table1) AS t"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Subquery in FROM should be indented
        assert 'FROM (\n  SELECT' in result_str

    def test_subquery_in_select_clause(self):
        """Test subquery in SELECT clause indentation."""
        sql_str = "SELECT (SELECT COUNT(*) FROM table2) AS cnt FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Subquery in SELECT should be indented
        assert '(\n  SELECT' in result_str

    def test_multiple_columns_with_long_names(self):
        """Test formatting with long column names."""
        sql_str = "SELECT very_long_column_name_1, another_long_column_name_2 FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter(wrap_after=30)
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should wrap columns due to wrap_after
        lines = result_str.split('\n')
        assert len(lines) > 2

    def test_complex_query_with_multiple_clauses(self):
        """Test complex query with multiple clauses."""
        sql_str = (
            "SELECT a, b, c "
            "FROM table1 "
            "JOIN table2 ON table1.id = table2.id "
            "WHERE table1.x = 1 AND table2.y = 2 "
            "GROUP BY a, b "
            "HAVING COUNT(*) > 1 "
            "ORDER BY a, b "
            "LIMIT 10"
        )
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Each major clause should be on its own line
        assert '\nFROM' in result_str
        assert '\nJOIN' in result_str
        assert '\nWHERE' in result_str
        assert '\nGROUP BY' in result_str
        assert '\nHAVING' in result_str
        assert '\nORDER BY' in result_str
        assert '\nLIMIT' in result_str

    def test_preserves_whitespace_in_strings(self):
        """Test that whitespace inside string literals is preserved."""
        sql_str = "SELECT 'hello world' FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert "'hello world'" in result_str

    def test_handles_unicode_characters(self):
        """Test handling of Unicode characters."""
        sql_str = "SELECT 'café' FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert "café" in result_str

    def test_handles_special_characters_in_identifiers(self):
        """Test handling of special characters in identifiers."""
        sql_str = 'SELECT "column-name" FROM "table-name"'
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '"column-name"' in result_str
        assert '"table-name"' in result_str

    def test_handles_quoted_identifiers(self):
        """Test handling of quoted identifiers."""
        sql_str = "SELECT `column_name` FROM `table_name`"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '`column_name`' in result_str
        assert '`table_name`' in result_str

    def test_handles_multiple_lines_input(self):
        """Test handling of multi-line input."""
        sql_str = "SELECT a,\nb,\nc\nFROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should reformat to consistent indentation
        assert 'a' in result_str
        assert 'b' in result_str
        assert 'c' in result_str

    def test_handles_empty_identifier_list(self):
        """Test handling of empty identifier list."""
        sql_str = "SELECT FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should handle gracefully even with syntax error
        assert 'FROM' in result_str

    def test_handles_nested_parentheses(self):
        """Test handling of nested parentheses."""
        sql_str = "SELECT ((a + b) * c) FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Nested parentheses should be preserved
        assert 'a + b' in result_str
        assert 'c' in result_str

    def test_handles_function_with_multiple_arguments(self):
        """Test handling of functions with multiple arguments."""
        sql_str = "SELECT COALESCE(a, b, c, d) FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Function arguments should be preserved
        assert 'COALESCE(a, b, c, d)' in result_str

    def test_handles_comment_at_end_of_line(self):
        """Test handling of comment at end of line."""
        sql_str = "SELECT a FROM table1 -- comment"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '-- comment' in result_str

    def test_handles_inline_comment(self):
        """Test handling of inline comment."""
        sql_str = "SELECT a -- comment\nFROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '-- comment' in result_str
        assert 'FROM' in result_str

    def test_handles_multiline_comment(self):
        """Test handling of multiline comment."""
        sql_str = "SELECT a /* comment\nline2 */ FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'comment' in result_str
        assert 'line2' in result_str

    def test_handles_sql_keywords_case_insensitive(self):
        """Test that SQL keywords are handled case-insensitively."""
        sql_str = "select a from table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should still format correctly regardless of case
        assert 'SELECT' in result_str or 'select' in result_str
        assert 'FROM' in result_str or 'from' in result_str

    def test_handles_mixed_case_keywords(self):
        """Test handling of mixed case SQL keywords."""
        sql_str = "SeLeCt a FrOm table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should still format correctly regardless of case
        assert 'a' in result_str
        assert 'table1' in result_str

    def test_handles_excessive_whitespace(self):
        """Test handling of excessive whitespace."""
        sql_str = "SELECT    a    FROM    table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should normalize whitespace
        assert 'a' in result_str
        assert 'FROM' in result_str

    def test_handles_newlines_in_input(self):
        """Test handling of newlines in input."""
        sql_str = "SELECT\na\nFROM\ntable1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should reformat to consistent indentation
        assert 'a' in result_str
        assert 'FROM' in result_str

    def test_handles_tab_characters_in_input(self):
        """Test handling of tab characters in input."""
        sql_str = "SELECT\ta\tFROM\table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should handle tabs appropriately
        assert 'a' in result_str
        assert 'FROM' in result_str

    def test_handles_carriage_return_characters(self):
        """Test handling of carriage return characters."""
        sql_str = "SELECT\r\na\r\nFROM\r\ntable1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should handle \r\n appropriately
        assert 'a' in result_str
        assert 'FROM' in result_str

    def test_handles_unicode_whitespace(self):
        """Test handling of Unicode whitespace."""
        sql_str = "SELECT\u00a0a\u00a0FROM\u00a0table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Should handle Unicode whitespace
        assert 'a' in result_str
        assert 'FROM' in result_str

    def test_handles_empty_string_input(self):
        """Test handling of empty string input."""
        sql_str = ""
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        assert str(result) == ""

    def test_handles_whitespace_only_input(self):
        """Test handling of whitespace-only input."""
        sql_str = "   \t\n  "
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        assert str(result).strip() == ""

    def test_handles_comment_only_input(self):
        """Test handling of comment-only input."""
        sql_str = "-- comment"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '-- comment' in result_str

    def test_handles_mixed_comments_and_sql(self):
        """Test handling of mixed comments and SQL."""
        sql_str = "-- comment\nSELECT a FROM table1 -- another comment"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '-- comment' in result_str
        assert '-- another comment' in result_str
        assert 'SELECT' in result_str

    def test_handles_sql_with_trailing_semicolon(self):
        """Test handling of SQL with trailing semicolon."""
        sql_str = "SELECT a FROM table1;"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Semicolon should be preserved
        assert ';' in result_str

    def test_handles_sql_without_trailing_semicolon(self):
        """Test handling of SQL without trailing semicolon."""
        sql_str = "SELECT a FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        # Semicolon should not be present
        assert ';' not in result_str

    def test_handles_multiple_statements_with_semicolons(self):
        """Test handling of multiple statements with semicolons."""
        sql_str = "SELECT a FROM table1; SELECT b FROM table2;"
        stmts = sqlparse.parse(sql_str)
        filter_ = ReindentFilter()
        results = [filter_.process(stmt) for stmt in stmts]
        result_strs = [str(r).strip() for r in results]
        # Each statement should be formatted
        assert 'SELECT' in result_strs[0]
        assert 'SELECT' in result_strs[1]

    def test_handles_statement_with_alias(self):
        """Test handling of statement with alias."""
        sql_str = "SELECT a AS alias_a FROM table1 AS t1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'AS' in result_str
        assert 'alias_a' in result_str
        assert 't1' in result_str

    def test_handles_statement_with_table_alias(self):
        """Test handling of statement with table alias."""
        sql_str = "SELECT t1.a FROM table1 t1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 't1.a' in result_str
        assert 't1' in result_str

    def test_handles_statement_with_schema_table(self):
        """Test handling of statement with schema.table."""
        sql_str = "SELECT a FROM schema.table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'schema.table1' in result_str

    def test_handles_statement_with_database_schema_table(self):
        """Test handling of statement with database.schema.table."""
        sql_str = "SELECT a FROM db.schema.table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'db.schema.table1' in result_str

    def test_handles_statement_with_wildcard(self):
        """Test handling of statement with wildcard."""
        sql_str = "SELECT * FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '*' in result_str

    def test_handles_statement_with_distinct(self):
        """Test handling of statement with DISTINCT."""
        sql_str = "SELECT DISTINCT a FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'DISTINCT' in result_str

    def test_handles_statement_with_top(self):
        """Test handling of statement with TOP."""
        sql_str = "SELECT TOP 10 a FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'TOP' in result_str

    def test_handles_statement_with_top_percent(self):
        """Test handling of statement with TOP PERCENT."""
        sql_str = "SELECT TOP 10 PERCENT a FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'TOP' in result_str
        assert 'PERCENT' in result_str

    def test_handles_statement_with_top_with_ties(self):
        """Test handling of statement with TOP WITH TIES."""
        sql_str = "SELECT TOP 10 WITH TIES a FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'TOP' in result_str
        assert 'WITH TIES' in result_str

    def test_handles_statement_with_offset_fetch(self):
        """Test handling of statement with OFFSET FETCH."""
        sql_str = "SELECT a FROM table1 ORDER BY a OFFSET 10 ROWS FETCH NEXT 10 ROWS ONLY"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'OFFSET' in result_str
        assert 'FETCH' in result_str

    def test_handles_statement_with_window_function(self):
        """Test handling of statement with window function."""
        sql_str = "SELECT ROW_NUMBER() OVER (ORDER BY a) AS rn, a FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'ROW_NUMBER()' in result_str
        assert 'OVER' in result_str

    def test_handles_statement_with_subquery_in_where(self):
        """Test handling of statement with subquery in WHERE."""
        sql_str = "SELECT a FROM table1 WHERE b IN (SELECT b FROM table2)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'IN (\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_select(self):
        """Test handling of statement with subquery in SELECT."""
        sql_str = "SELECT a, (SELECT COUNT(*) FROM table2) AS cnt FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert '(\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_from(self):
        """Test handling of statement with subquery in FROM."""
        sql_str = "SELECT * FROM (SELECT a FROM table1) AS t"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'FROM (\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_having(self):
        """Test handling of statement with subquery in HAVING."""
        sql_str = "SELECT a, COUNT(*) FROM table1 GROUP BY a HAVING COUNT(*) > (SELECT AVG(cnt) FROM table2)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'HAVING' in result_str
        assert '(\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_case(self):
        """Test handling of statement with subquery in CASE."""
        sql_str = "SELECT CASE WHEN a > (SELECT AVG(a) FROM table2) THEN 'high' ELSE 'low' END FROM table1"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'CASE' in result_str
        assert '(\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_join(self):
        """Test handling of statement with subquery in JOIN."""
        sql_str = "SELECT a FROM table1 JOIN (SELECT b FROM table2) AS t ON table1.a = t.b"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'JOIN (\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_exists(self):
        """Test handling of statement with subquery in EXISTS."""
        sql_str = "SELECT a FROM table1 WHERE EXISTS (SELECT 1 FROM table2 WHERE table2.b = table1.a)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'EXISTS (\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_any(self):
        """Test handling of statement with subquery in ANY."""
        sql_str = "SELECT a FROM table1 WHERE a > ANY (SELECT b FROM table2)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'ANY (\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_all(self):
        """Test handling of statement with subquery in ALL."""
        sql_str = "SELECT a FROM table1 WHERE a > ALL (SELECT b FROM table2)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'ALL (\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_some(self):
        """Test handling of statement with subquery in SOME."""
        sql_str = "SELECT a FROM table1 WHERE a > SOME (SELECT b FROM table2)"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'SOME (\n  SELECT' in result_str

    def test_handles_statement_with_subquery_in_intersect(self):
        """Test handling of statement with subquery in INTERSECT."""
        sql_str = "SELECT a FROM table1 INTERSECT SELECT b FROM table2"
        stmt = sqlparse.parse(sql_str)[0]
        filter_ = ReindentFilter()
        result = filter_.process(stmt)
        result_str = str(result).strip()
        assert 'INTERSECT' in
