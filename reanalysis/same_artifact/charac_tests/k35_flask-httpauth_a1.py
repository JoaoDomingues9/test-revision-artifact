import pytest
from flask import Flask, request, session
from flask_httpauth import HTTPDigestAuth
from hashlib import md5
import hmac
from random import SystemRandom, Random


@pytest.fixture
def app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'test-secret-key'
    return app


@pytest.fixture
def auth(app):
    return HTTPDigestAuth()


@pytest.fixture
def client(app, auth):
    @app.route('/protected')
    @auth.login_required
    def protected():
        return 'OK'

    @app.route('/login')
    def login():
        return 'Login page'

    return app.test_client()


class TestHTTPDigestAuthInit:
    def test_default_init(self, app):
        auth = HTTPDigestAuth()
        assert auth.scheme == 'Digest'
        assert auth.realm is None
        assert auth.use_ha1_pw is False
        assert auth.qop == ['auth']
        assert auth.algorithm == 'MD5'
        assert auth.generate_nonce_callback is not None
        assert auth.verify_nonce_callback is not None
        assert auth.generate_opaque_callback is not None
        assert auth.verify_opaque_callback is not None

    def test_custom_scheme(self, app):
        auth = HTTPDigestAuth(scheme='MyDigest')
        assert auth.scheme == 'MyDigest'

    def test_custom_realm(self, app):
        auth = HTTPDigestAuth(realm='MyRealm')
        assert auth.realm == 'MyRealm'

    def test_use_ha1_pw_true(self, app):
        auth = HTTPDigestAuth(use_ha1_pw=True)
        assert auth.use_ha1_pw is True

    def test_qop_as_string(self, app):
        auth = HTTPDigestAuth(qop='auth, auth-int')
        assert auth.qop == ['auth', 'auth-int']

    def test_qop_as_list(self, app):
        auth = HTTPDigestAuth(qop=['auth', 'auth-int'])
        assert auth.qop == ['auth', 'auth-int']

    def test_qop_none(self, app):
        auth = HTTPDigestAuth(qop=None)
        assert auth.qop is None

    def test_algorithm_md5(self, app):
        auth = HTTPDigestAuth(algorithm='MD5')
        assert auth.algorithm == 'MD5'

    def test_algorithm_md5_case_insensitive(self, app):
        auth = HTTPDigestAuth(algorithm='md5')
        assert auth.algorithm == 'MD5'

    def test_algorithm_md5_sess(self, app):
        auth = HTTPDigestAuth(algorithm='MD5-Sess')
        assert auth.algorithm == 'MD5-Sess'

    def test_algorithm_md5_sess_case_insensitive(self, app):
        auth = HTTPDigestAuth(algorithm='md5-sess')
        assert auth.algorithm == 'MD5-Sess'

    def test_invalid_algorithm_raises_value_error(self, app):
        with pytest.raises(ValueError) as exc_info:
            HTTPDigestAuth(algorithm='SHA-256')
        assert str(exc_info.value) == 'Algorithm SHA-256 is not supported'


class TestGenerateHa1:
    def test_generate_ha1_basic(self, app):
        auth = HTTPDigestAuth(realm='TestRealm')
        ha1 = auth.generate_ha1('user', 'pass')
        expected = md5(b'user:TestRealm:pass').hexdigest()
        assert ha1 == expected

    def test_generate_ha1_with_special_chars(self, app):
        auth = HTTPDigestAuth(realm='Test:Realm')
        ha1 = auth.generate_ha1('user@domain.com', 'p@ss:w0rd')
        expected = md5(b'user@domain.com:Test:Realm:p@ss:w0rd').hexdigest()
        assert ha1 == expected


class TestAuthenticateHeader:
    def test_authenticate_header_with_qop(self, app, auth):
        with app.app_context():
            header = auth.authenticate_header()
            assert header.startswith('Digest ')
            assert 'realm=' in header
            assert 'nonce=' in header
            assert 'opaque=' in header
            assert 'algorithm=MD5' in header
            assert 'qop="auth"' in header

    def test_authenticate_header_without_qop(self, app):
        auth = HTTPDigestAuth(qop=None)
        with app.app_context():
            header = auth.authenticate_header()
            assert header.startswith('Digest ')
            assert 'realm=' in header
            assert 'nonce=' in header
            assert 'opaque=' in header
            assert 'algorithm=MD5' in header
            assert 'qop=' not in header


class TestLoginRequired:
    def test_no_auth_header_returns_401(self, app, auth, client):
        response = client.get('/protected')
        assert response.status_code == 401
        assert 'WWW-Authenticate' in response.headers
        assert response.headers['WWW-Authenticate'].startswith('Digest ')

    def test_invalid_credentials_return_401(self, app, auth, client):
        @auth.get_password
        def get_password(username):
            if username == 'user':
                return 'pass'
            return None

        # Send correct realm but wrong password
        response = client.get('/protected',
                              headers={'Authorization': 'Digest username="user", realm="None", nonce="test", uri="/protected", response="invalid"'})
        assert response.status_code == 401

    def test_missing_required_fields_in_auth_header(self, app, auth, client):
        @auth.get_password
        def get_password(username):
            return 'pass'

        # Missing username
        response = client.get('/protected',
                              headers={'Authorization': 'Digest realm="None", nonce="test", uri="/protected", response="invalid"'})
        assert response.status_code == 401

        # Missing realm
        response = client.get('/protected',
                              headers={'Authorization': 'Digest username="user", nonce="test", uri="/protected", response="invalid"'})
        assert response.status_code == 401

        # Missing uri
        response = client.get('/protected',
                              headers={'Authorization': 'Digest username="user", realm="None", nonce="test", response="invalid"'})
        assert response.status_code == 401

        # Missing nonce
        response = client.get('/protected',
                              headers={'Authorization': 'Digest username="user", realm="None", uri="/protected", response="invalid"'})
        assert response.status_code == 401

        # Missing response
        response = client.get('/protected',
                              headers={'Authorization': 'Digest username="user", realm="None", uri="/protected", nonce="test"'})
        assert response.status_code == 401

        # Missing stored_password_or_ha1 (empty string)
        response = client.get('/protected',
                              headers={'Authorization': 'Digest username="user", realm="None", uri="/protected", nonce="test", response="invalid"'})
        assert response.status_code == 401


class TestVerifyCallbacks:
    def test_custom_generate_nonce(self, app):
        auth = HTTPDigestAuth()

        @auth.generate_nonce
        def custom_generate_nonce():
            return 'custom-nonce'

        assert auth.get_nonce() == 'custom-nonce'

    def test_custom_verify_nonce(self, app):
        auth = HTTPDigestAuth()

        @auth.verify_nonce
        def custom_verify_nonce(nonce):
            return nonce == 'valid-nonce'

        with app.app_context():
            assert auth.verify_nonce_callback('valid-nonce') is True
            assert auth.verify_nonce_callback('invalid-nonce') is False

    def test_custom_generate_opaque(self, app):
        auth = HTTPDigestAuth()

        @auth.generate_opaque
        def custom_generate_opaque():
            return 'custom-opaque'

        assert auth.get_opaque() == 'custom-opaque'

    def test_custom_verify_opaque(self, app):
        auth = HTTPDigestAuth()

        @auth.verify_opaque
        def custom_verify_opaque(opaque):
            return opaque == 'valid-opaque'

        with app.app_context():
            assert auth.verify_opaque_callback('valid-opaque') is True
            assert auth.verify_opaque_callback('invalid-opaque') is False


class TestAuthenticateMethod:
    def test_authenticate_with_valid_credentials(self, app):
        auth = HTTPDigestAuth(realm='TestRealm')

        @auth.get_password
        def get_password(username):
            if username == 'user':
                return 'pass'
            return None

        # Generate HA1
        ha1 = auth.generate_ha1('user', 'pass')

        # Simulate a valid request
        with app.test_request_context(method='GET', path='/protected'):
            from flask_httpauth import HTTPDigestAuth
            auth_obj = HTTPDigestAuth(realm='TestRealm')

            @auth_obj.get_password
            def get_password2(username):
                if username == 'user':
                    return 'pass'
                return None

            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'test-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth'
                response = ''
                opaque = 'test-opaque'

            # Generate expected response
            a1 = 'user:TestRealm:pass'
            ha1 = md5(a1.encode()).hexdigest()
            a2 = 'GET:/protected'
            ha2 = md5(a2.encode()).hexdigest()
            a3 = ha1 + ':' + 'test-nonce' + ':' + '00000001' + ':' + 'test-cnonce' + ':auth:' + ha2
            expected_response = md5(a3.encode()).hexdigest()

            mock_auth = MockAuth()
            mock_auth.response = expected_response

            # Set up callbacks
            @auth_obj.generate_nonce
            def gen_nonce():
                return 'test-nonce'

            @auth_obj.verify_nonce
            def ver_nonce(nonce):
                return nonce == 'test-nonce'

            @auth_obj.generate_opaque
            def gen_opaque():
                return 'test-opaque'

            @auth_obj.verify_opaque
            def ver_opaque(opaque):
                return opaque == 'test-opaque'

            result = auth_obj.authenticate(mock_auth, 'pass')
            assert result is True

    def test_authenticate_with_ha1(self, app):
        auth = HTTPDigestAuth(realm='TestRealm', use_ha1_pw=True)

        @auth.get_password
        def get_password(username):
            if username == 'user':
                return auth.generate_ha1('user', 'pass')
            return None

        with app.test_request_context(method='GET', path='/protected'):
            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'test-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth'
                response = ''
                opaque = 'test-opaque'

            # Generate expected response using HA1
            ha1 = auth.generate_ha1('user', 'pass')
            a2 = 'GET:/protected'
            ha2 = md5(a2.encode()).hexdigest()
            a3 = ha1 + ':' + 'test-nonce' + ':' + '00000001' + ':' + 'test-cnonce' + ':auth:' + ha2
            expected_response = md5(a3.encode()).hexdigest()

            mock_auth = MockAuth()
            mock_auth.response = expected_response

            # Set up callbacks
            @auth.generate_nonce
            def gen_nonce():
                return 'test-nonce'

            @auth.verify_nonce
            def ver_nonce(nonce):
                return nonce == 'test-nonce'

            @auth.generate_opaque
            def gen_opaque():
                return 'test-opaque'

            @auth.verify_opaque
            def ver_opaque(opaque):
                return opaque == 'test-opaque'

            result = auth.authenticate(mock_auth, ha1)
            assert result is True

    def test_authenticate_with_md5_sess_algorithm(self, app):
        auth = HTTPDigestAuth(realm='TestRealm', algorithm='MD5-Sess')

        @auth.get_password
        def get_password(username):
            if username == 'user':
                return 'pass'
            return None

        with app.test_request_context(method='GET', path='/protected'):
            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'test-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth'
                response = ''
                opaque = 'test-opaque'

            # Generate expected response using MD5-Sess
            ha1 = auth.generate_ha1('user', 'pass')
            ha1 = md5((ha1 + ':' + 'test-nonce' + ':' + 'test-cnonce').encode()).hexdigest()
            a2 = 'GET:/protected'
            ha2 = md5(a2.encode()).hexdigest()
            a3 = ha1 + ':' + 'test-nonce' + ':' + '00000001' + ':' + 'test-cnonce' + ':auth:' + ha2
            expected_response = md5(a3.encode()).hexdigest()

            mock_auth = MockAuth()
            mock_auth.response = expected_response

            # Set up callbacks
            @auth.generate_nonce
            def gen_nonce():
                return 'test-nonce'

            @auth.verify_nonce
            def ver_nonce(nonce):
                return nonce == 'test-nonce'

            @auth.generate_opaque
            def gen_opaque():
                return 'test-opaque'

            @auth.verify_opaque
            def ver_opaque(opaque):
                return opaque == 'test-opaque'

            result = auth.authenticate(mock_auth, 'pass')
            assert result is True

    def test_authenticate_with_invalid_nonce(self, app):
        auth = HTTPDigestAuth(realm='TestRealm')

        @auth.get_password
        def get_password(username):
            if username == 'user':
                return 'pass'
            return None

        with app.test_request_context(method='GET', path='/protected'):
            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'invalid-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth'
                response = 'any'
                opaque = 'test-opaque'

            # Set up callbacks
            @auth.generate_nonce
            def gen_nonce():
                return 'valid-nonce'

            @auth.verify_nonce
            def ver_nonce(nonce):
                return nonce == 'valid-nonce'

            @auth.generate_opaque
            def gen_opaque():
                return 'test-opaque'

            @auth.verify_opaque
            def ver_opaque(opaque):
                return opaque == 'test-opaque'

            result = auth.authenticate(MockAuth(), 'pass')
            assert result is False

    def test_authenticate_with_invalid_opaque(self, app):
        auth = HTTPDigestAuth(realm='TestRealm')

        @auth.get_password
        def get_password(username):
            if username == 'user':
                return 'pass'
            return None

        with app.test_request_context(method='GET', path='/protected'):
            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'test-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth'
                response = 'any'
                opaque = 'invalid-opaque'

            # Set up callbacks
            @auth.generate_nonce
            def gen_nonce():
                return 'test-nonce'

            @auth.verify_nonce
            def ver_nonce(nonce):
                return nonce == 'test-nonce'

            @auth.generate_opaque
            def gen_opaque():
                return 'valid-opaque'

            @auth.verify_opaque
            def ver_opaque(opaque):
                return opaque == 'valid-opaque'

            result = auth.authenticate(MockAuth(), 'pass')
            assert result is False

    def test_authenticate_with_invalid_qop(self, app):
        auth = HTTPDigestAuth(realm='TestRealm')

        @auth.get_password
        def get_password(username):
            if username == 'user':
                return 'pass'
            return None

        with app.test_request_context(method='GET', path='/protected'):
            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'test-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth-int'  # Not in supported qop list
                response = 'any'
                opaque = 'test-opaque'

            # Set up callbacks
            @auth.generate_nonce
            def gen_nonce():
                return 'test-nonce'

            @auth.verify_nonce
            def ver_nonce(nonce):
                return nonce == 'test-nonce'

            @auth.generate_opaque
            def gen_opaque():
                return 'test-opaque'

            @auth.verify_opaque
            def ver_opaque(opaque):
                return opaque == 'test-opaque'

            result = auth.authenticate(MockAuth(), 'pass')
            assert result is False

    def test_authenticate_with_empty_stored_password(self, app):
        auth = HTTPDigestAuth(realm='TestRealm')

        with app.test_request_context(method='GET', path='/protected'):
            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'test-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth'
                response = 'any'
                opaque = 'test-opaque'

            result = auth.authenticate(MockAuth(), '')
            assert result is False

    def test_authenticate_with_none_stored_password(self, app):
        auth = HTTPDigestAuth(realm='TestRealm')

        with app.test_request_context(method='GET', path='/protected'):
            # Create a mock auth object
            class MockAuth:
                username = 'user'
                realm = 'TestRealm'
                uri = '/protected'
                nonce = 'test-nonce'
                nc = '00000001'
                cnonce = 'test-cnonce'
                qop = 'auth'
                response = 'any'
                opaque = 'test-opaque'

            result = auth.authenticate(MockAuth(), None)
            assert result is False
