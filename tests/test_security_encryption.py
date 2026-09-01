import pytest
from security.encryption import EncryptionManager, PasswordManager, SecureComparator


@pytest.fixture
def em():
    return EncryptionManager(master_key=b"test-master-key-32-bytes-long!!!!")


@pytest.fixture
def pm():
    return PasswordManager()


class TestEncryption:
    def test_encrypt_decrypt(self, em):
        plaintext = b"Hello, World!"
        encrypted = em.encrypt(plaintext)
        decrypted = em.decrypt(encrypted)
        assert decrypted == plaintext

    def test_encrypt_decrypt_empty(self, em):
        plaintext = b""
        encrypted = em.encrypt(plaintext)
        decrypted = em.decrypt(encrypted)
        assert decrypted == plaintext

    def test_encrypt_decrypt_string(self, em):
        text = "Secret message"
        encrypted = em.encrypt_string(text)
        decrypted = em.decrypt_string(encrypted)
        assert decrypted == text

    def test_different_encryptions_differ(self, em):
        encrypted1 = em.encrypt(b"same")
        encrypted2 = em.encrypt(b"same")
        assert encrypted1.ciphertext != encrypted2.ciphertext

    def test_with_associated_data(self, em):
        plaintext = b"authenticated data"
        aad = b"context"
        encrypted = em.encrypt(plaintext, aad)
        decrypted = em.decrypt(encrypted, aad)
        assert decrypted == plaintext

    def test_wrong_aad_fails(self, em):
        plaintext = b"authenticated data"
        encrypted = em.encrypt(plaintext, b"correct")
        with pytest.raises(Exception):
            em.decrypt(encrypted, b"wrong")


class TestPasswordManager:
    def test_hash_and_verify(self, pm):
        password = "MySecureP@ssw0rd!"
        hashed = pm.hash_password(password)
        assert pm.verify_password(password, hashed)

    def test_wrong_password_fails(self, pm):
        hashed = pm.hash_password("correct")
        assert not pm.verify_password("wrong", hashed)

    def test_different_hashes(self, pm):
        h1 = pm.hash_password("password")
        h2 = pm.hash_password("password")
        assert h1 != h2

    def test_check_strength_valid(self, pm):
        result = pm.check_password_strength("MySecureP@ss!X9z")
        assert result["valid"]

    def test_check_strength_too_short(self, pm):
        result = pm.check_password_strength("Short1!")
        assert not result["valid"]

    def test_generate_password(self, pm):
        password = pm.generate_password(16)
        assert len(password) == 16
        result = pm.check_password_strength(password)
        assert result["valid"]


class TestSecureComparator:
    def test_compare_equal(self):
        assert SecureComparator.compare("abc", "abc")

    def test_compare_not_equal(self):
        assert not SecureComparator.compare("abc", "def")

    def test_compare_bytes_equal(self):
        assert SecureComparator.compare_bytes(b"abc", b"abc")

    def test_compare_bytes_not_equal(self):
        assert not SecureComparator.compare_bytes(b"abc", b"def")
