import pytest
from security.security_headers import InputValidator, OutputSanitizer, SecurityHeaders


class TestInputValidator:
    def test_detect_sql_injection(self):
        v = InputValidator()
        assert v.detect_sql_injection("'; DROP TABLE users; --")
        assert v.detect_sql_injection("1 UNION SELECT * FROM users")
        assert not v.detect_sql_injection("hello world")

    def test_detect_xss(self):
        v = InputValidator()
        assert v.detect_xss("<script>alert('xss')</script>")
        assert v.detect_xss("javascript:alert(1)")
        assert not v.detect_xss("normal text")

    def test_detect_path_traversal(self):
        v = InputValidator()
        assert v.detect_path_traversal("../../../etc/passwd")
        assert not v.detect_path_traversal("normal/path")

    def test_detect_command_injection(self):
        v = InputValidator()
        assert v.detect_command_injection("hello; rm -rf /")
        assert not v.detect_command_injection("hello world")

    def test_scan_threats(self):
        v = InputValidator()
        threats = v.scan_threats("'; DROP TABLE users; --")
        assert "sql_injection" in threats

    def test_sanitize_filename(self):
        v = InputValidator()
        assert v.sanitize_filename("../../../etc/passwd") == "passwd"
        assert v.sanitize_filename("normal.txt") == "normal.txt"
        assert v.sanitize_filename(".hidden") != ".hidden"


class TestOutputSanitizer:
    def test_escape_html(self):
        s = OutputSanitizer()
        result = s.escape_html('<script>alert("xss")</script>')
        assert "<script>" not in result
        assert "&lt;" in result

    def test_sanitize_html(self):
        s = OutputSanitizer()
        result = s.sanitize_html('<script>alert(1)</script>Hello')
        assert "<script>" not in result

    def test_strip_dangerous_content(self):
        s = OutputSanitizer()
        result = s.strip_dangerous_content('<img onerror="alert(1)" src="x">')
        assert "onerror" not in result


class TestSecurityHeaders:
    def test_get_headers(self):
        sh = SecurityHeaders()
        headers = sh.get_headers()
        assert "Strict-Transport-Security" in headers
        assert "X-Content-Type-Options" in headers
        assert "X-Frame-Options" in headers
        assert "X-Request-ID" in headers

    def test_api_headers_no_csp(self):
        sh = SecurityHeaders()
        headers = sh.get_headers(is_api=True)
        csp = headers.get("Content-Security-Policy", "")
        assert "default-src 'none'" in csp

    def test_csrf_token_generation(self):
        sh = SecurityHeaders()
        token = sh.generate_csrf_token("session123")
        assert len(token) == 64

    def test_csrf_token_validation(self):
        sh = SecurityHeaders()
        token = sh.generate_csrf_token("session123")
        assert sh.validate_csrf_token(token, "session123")
        assert not sh.validate_csrf_token("wrong", "session123")
