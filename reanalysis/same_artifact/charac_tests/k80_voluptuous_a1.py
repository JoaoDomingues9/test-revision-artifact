import pytest
from voluptuous import Schema, MultipleInvalid
from voluptuous.validators import Url, FqdnUrl, UrlInvalid


class TestUrlValidator:
    """Characterisation tests for the Url validator."""

    def test_valid_http_url(self):
        """Url should accept valid HTTP URLs with scheme and netloc."""
        schema = Schema(Url())
        result = schema('http://w3.org')
        assert result == 'http://w3.org'

    def test_valid_https_url(self):
        """Url should accept valid HTTPS URLs."""
        schema = Schema(Url())
        result = schema('https://example.com/path?query=value')
        assert result == 'https://example.com/path?query=value'

    def test_valid_ftp_url(self):
        """Url should accept valid FTP URLs."""
        schema = Schema(Url())
        result = schema('ftp://ftp.example.com/file.txt')
        assert result == 'ftp://ftp.example.com/file.txt'

    def test_url_with_port(self):
        """Url should accept URLs with port numbers."""
        schema = Schema(Url())
        result = schema('http://localhost:8080/path')
        assert result == 'http://localhost:8080/path'

    def test_url_with_path(self):
        """Url should accept URLs with paths."""
        schema = Schema(Url())
        result = schema('http://example.com/some/path')
        assert result == 'http://example.com/some/path'

    def test_url_with_query_and_fragment(self):
        """Url should accept URLs with query strings and fragments."""
        schema = Schema(Url())
        result = schema('http://example.com/path?query=value#fragment')
        assert result == 'http://example.com/path?query=value#fragment'

    def test_url_with_credentials(self):
        """Url should accept URLs with embedded credentials."""
        schema = Schema(Url())
        result = schema('http://user:pass@example.com')
        assert result == 'http://user:pass@example.com'

    def test_url_rejects_non_string(self):
        """Url should reject non-string inputs."""
        schema = Schema(Url())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(1)
        assert 'expected a URL' in str(exc_info.value)

    def test_url_rejects_string_without_scheme(self):
        """Url should reject URLs without a scheme."""
        schema = Schema(Url())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('example.com/path')
        assert 'expected a URL' in str(exc_info.value)

    def test_url_rejects_string_without_netloc(self):
        """Url should reject URLs without a netloc (host)."""
        schema = Schema(Url())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('http://')
        assert 'expected a URL' in str(exc_info.value)

    def test_url_rejects_empty_string(self):
        """Url should reject empty strings."""
        schema = Schema(Url())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('')
        assert 'expected a URL' in str(exc_info.value)

    def test_url_rejects_none(self):
        """Url should reject None."""
        schema = Schema(Url())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(None)
        assert 'expected a URL' in str(exc_info.value)

    def test_url_rejects_url_with_only_scheme(self):
        """Url should reject URLs with only a scheme and no host."""
        schema = Schema(Url())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('http:')
        assert 'expected a URL' in str(exc_info.value)


class TestFqdnUrlValidator:
    """Characterisation tests for the FqdnUrl validator."""

    def test_valid_fqdn_url(self):
        """FqdnUrl should accept valid URLs with a domain containing a dot."""
        schema = Schema(FqdnUrl())
        result = schema('http://w3.org')
        assert result == 'http://w3.org'

    def test_valid_fqdn_url_with_subdomain(self):
        """FqdnUrl should accept URLs with subdomains."""
        schema = Schema(FqdnUrl())
        result = schema('https://sub.example.com/path')
        assert result == 'https://sub.example.com/path'

    def test_valid_fqdn_url_with_multiple_dots(self):
        """FqdnUrl should accept URLs with multiple dots in the domain."""
        schema = Schema(FqdnUrl())
        result = schema('http://a.b.c.example.co.uk')
        assert result == 'http://a.b.c.example.co.uk'

    def test_fqdn_url_rejects_localhost(self):
        """FqdnUrl should reject URLs with 'localhost' as the host (no dot)."""
        schema = Schema(FqdnUrl())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('http://localhost/')
        assert 'expected a fully qualified domain name URL' in str(exc_info.value)

    def test_fqdn_url_rejects_ip_address(self):
        """FqdnUrl should reject URLs with IP addresses as the host."""
        schema = Schema(FqdnUrl())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('http://127.0.0.1/')
        assert 'expected a fully qualified domain name URL' in str(exc_info.value)

    def test_fqdn_url_rejects_url_without_netloc(self):
        """FqdnUrl should reject URLs without a netloc."""
        schema = Schema(FqdnUrl())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('http://')
        assert 'expected a fully qualified domain name URL' in str(exc_info.value)

    def test_fqdn_url_rejects_non_string(self):
        """FqdnUrl should reject non-string inputs."""
        schema = Schema(FqdnUrl())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(1)
        assert 'expected a fully qualified domain name URL' in str(exc_info.value)

    def test_fqdn_url_rejects_empty_string(self):
        """FqdnUrl should reject empty strings."""
        schema = Schema(FqdnUrl())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('')
        assert 'expected a fully qualified domain name URL' in str(exc_info.value)

    def test_fqdn_url_rejects_none(self):
        """FqdnUrl should reject None."""
        schema = Schema(FqdnUrl())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(None)
        assert 'expected a fully qualified domain name URL' in str(exc_info.value)

    def test_fqdn_url_rejects_url_with_scheme_but_no_host(self):
        """FqdnUrl should reject URLs with scheme but no host."""
        schema = Schema(FqdnUrl())
        with pytest.raises(MultipleInvalid) as exc_info:
            schema('http:')
        assert 'expected a fully qualified domain name URL' in str(exc_info.value)

    def test_fqdn_url_preserves_url_with_port(self):
        """FqdnUrl should accept URLs with port numbers as long as domain has a dot."""
        schema = Schema(FqdnUrl())
        result = schema('http://example.com:8080/path')
        assert result == 'http://example.com:8080/path'

    def test_fqdn_url_preserves_url_with_credentials(self):
        """FqdnUrl should accept URLs with credentials if domain has a dot."""
        schema = Schema(FqdnUrl())
        result = schema('http://user:pass@example.com')
        assert result == 'http://user:pass@example.com'
