import pytest

from app.llm import client


class PrivateEnvironmentFile:
    def exists(self):
        return True

    def read_text(self, **kwargs):
        raise PermissionError('service account cannot read a root-owned environment file')


def test_complete_service_environment_works_without_reading_private_file(monkeypatch):
    monkeypatch.setattr(client, 'ENV_PATH', PrivateEnvironmentFile())
    monkeypatch.setenv('DASHSCOPE_API_KEY', 'unit-service-key')
    monkeypatch.setenv('DASHSCOPE_BASE_URL', 'https://example.invalid/v1')
    monkeypatch.setenv('DASHSCOPE_MODEL', 'text-model')
    assert client._configuration() == ('unit-service-key', 'https://example.invalid/v1', 'text-model')


def test_partial_environment_still_requires_readable_fallback(monkeypatch):
    monkeypatch.setattr(client, 'ENV_PATH', PrivateEnvironmentFile())
    monkeypatch.setenv('DASHSCOPE_API_KEY', 'unit-service-key')
    monkeypatch.delenv('DASHSCOPE_BASE_URL', raising=False)
    monkeypatch.delenv('DASHSCOPE_MODEL', raising=False)
    with pytest.raises(client.LLMError, match='无法读取 .env'):
        client._configuration()


def test_explicit_empty_service_key_is_rejected_instead_of_using_file_key(monkeypatch, tmp_path):
    file = tmp_path / '.env'
    file.write_text('DASHSCOPE_API_KEY=file-key\nDASHSCOPE_BASE_URL=https://example.invalid/v1\nDASHSCOPE_MODEL=text-model\n')
    monkeypatch.setattr(client, 'ENV_PATH', file)
    monkeypatch.setenv('DASHSCOPE_API_KEY', '')
    monkeypatch.setenv('DASHSCOPE_BASE_URL', 'https://example.invalid/v1')
    monkeypatch.setenv('DASHSCOPE_MODEL', 'text-model')
    with pytest.raises(client.LLMError, match='DASHSCOPE_API_KEY'):
        client._configuration()
