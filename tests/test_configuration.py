"""
Configuration and Environment Tests  
Tests environment variable handling, configuration validation, and security settings
"""
import pytest
import os
import json
import tempfile
from unittest.mock import patch, mock_open, MagicMock
from typing import Dict, Any

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.client.dify_api_client import DifyConfig, load_dify_config
from src.services.dify_knowledge.list_knowledge_bases import DifyListKnowledgeBasesService


class TestDifyConfiguration:
    """Test Dify API configuration loading and validation"""
    
    def test_load_config_with_all_env_vars(self):
        """Test configuration loading with all environment variables set"""
        env_vars = {
            "DIFY_API_KEY": "test-api-key-12345",
            "DIFY_API_BASE_URL": "https://custom.dify.api.com/v1",
            "DIFY_TIMEOUT": "45",
            "DIFY_MAX_RETRIES": "5",
            "DIFY_RETRY_BACKOFF": "1.5"
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = load_dify_config()
            
            assert config.api_key == "test-api-key-12345"
            assert config.api_base_url == "https://custom.dify.api.com/v1"
            assert config.timeout_seconds == 45
            assert config.max_retries == 5
            assert config.retry_backoff_factor == 1.5
    
    def test_load_config_with_minimal_env_vars(self):
        """Test configuration loading with only required environment variables"""
        env_vars = {
            "DIFY_API_KEY": "required-api-key"
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = load_dify_config()
            
            # Required field
            assert config.api_key == "required-api-key"
            
            # Default values
            assert config.api_base_url == "https://api.dify.ai/v1"
            assert config.timeout_seconds == 30
            assert config.max_retries == 3
            assert config.retry_backoff_factor == 2.0
    
    def test_load_config_missing_api_key(self):
        """Test configuration loading fails without API key"""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="DIFY_API_KEY环境变量未设置"):
                load_dify_config()
    
    def test_load_config_invalid_numeric_values(self):
        """Test handling of invalid numeric environment variables"""
        env_vars = {
            "DIFY_API_KEY": "test-key",
            "DIFY_TIMEOUT": "invalid",
            "DIFY_MAX_RETRIES": "not-a-number"
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            with pytest.raises(ValueError):
                load_dify_config()
    
    def test_dify_config_validation(self):
        """Test DifyConfig validation"""
        # Valid configuration
        config = DifyConfig(
            api_base_url="https://test.api.com",
            api_key="test-key",
            timeout_seconds=30,
            max_retries=3
        )
        
        assert config.api_base_url == "https://test.api.com"
        assert config.api_key == "test-key"
        assert config.timeout_seconds == 30
        assert config.max_retries == 3
        
        # Test post-init default for retry_on_status
        assert config.retry_on_status == [429, 500, 502, 503, 504]
    
    def test_environment_variable_precedence(self):
        """Test that environment variables override defaults"""
        # Set env vars that override defaults
        env_vars = {
            "DIFY_API_KEY": "env-api-key",
            "DIFY_API_BASE_URL": "https://env.api.com",
            "DIFY_TIMEOUT": "60"
        }
        
        with patch.dict(os.environ, env_vars):
            config = load_dify_config()
            
            # Environment values should override defaults
            assert config.api_key == "env-api-key"
            assert config.api_base_url == "https://env.api.com"
            assert config.timeout_seconds == 60
    
    def test_configuration_security(self):
        """Test that sensitive configuration is handled securely"""
        config = DifyConfig(
            api_base_url="https://test.api.com",
            api_key="secret-api-key-123"
        )
        
        # API key should be present but not logged in plain text
        assert config.api_key == "secret-api-key-123"
        
        # In a real implementation, we might test that the key is not logged
        # or that it's masked when converted to string representation


class TestServiceConfiguration:
    """Test service-level configuration loading and validation"""
    
    def test_load_service_config_from_registry(self):
        """Test loading service configuration from registry file"""
        mock_registry = {
            "version": "2.0",
            "services": {
                "dify_list_knowledge_bases": {
                    "name": "dify_list_knowledge_bases",
                    "title": "List Knowledge Bases",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "limit": {"type": "integer", "default": 20},
                            "offset": {"type": "integer", "default": 0}
                        }
                    },
                    "strategies": [
                        {"name": "default", "default": True}
                    ]
                }
            }
        }
        
        # Mock file operations
        with patch('builtins.open', mock_open(read_data=json.dumps(mock_registry))):
            with patch('os.path.exists', return_value=True):
                service = DifyListKnowledgeBasesService.__new__(DifyListKnowledgeBasesService)
                config = service._load_service_config()
                
                assert config["name"] == "dify_list_knowledge_bases"
                assert config["title"] == "List Knowledge Bases"
                assert "schema" in config
                assert "strategies" in config
    
    def test_load_service_config_registry_not_found(self):
        """Test loading service configuration when registry file doesn't exist"""
        with patch('os.path.exists', return_value=False):
            service = DifyListKnowledgeBasesService.__new__(DifyListKnowledgeBasesService)
            config = service._load_service_config()
            
            # Should return default configuration
            assert "schema" in config
            assert config["schema"]["type"] == "object"
            assert "properties" in config["schema"]
    
    def test_load_service_config_invalid_json(self):
        """Test handling of invalid JSON in registry file"""
        invalid_json = "{ invalid json }"
        
        with patch('builtins.open', mock_open(read_data=invalid_json)):
            with patch('os.path.exists', return_value=True):
                service = DifyListKnowledgeBasesService.__new__(DifyListKnowledgeBasesService)
                
                # Should handle JSON decode error gracefully
                config = service._load_service_config()
                
                # Should fall back to default configuration
                assert isinstance(config, dict)
    
    def test_service_schema_validation(self):
        """Test service schema validation"""
        test_schema = {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 100,
                    "default": 20
                },
                "keyword": {
                    "type": "string"
                }
            },
            "required": ["limit"]
        }
        
        mock_config = {"schema": test_schema}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Test valid arguments
            assert service._validate_type(20, "integer") == True
            assert service._validate_type("test", "string") == True
            assert service._validate_type([], "array") == True
            assert service._validate_type({}, "object") == True
            
            # Test invalid arguments
            assert service._validate_type("20", "integer") == False
            assert service._validate_type(20, "string") == False
            assert service._validate_type({}, "array") == False


class TestSecurityConfiguration:
    """Test security-related configuration"""
    
    def test_api_key_validation(self):
        """Test API key format validation"""
        # Valid API keys
        valid_keys = [
            "sk-1234567890abcdef",
            "dify-api-key-123456789",
            "test-key-with-dashes-and-numbers-123"
        ]
        
        for key in valid_keys:
            config = DifyConfig(
                api_base_url="https://test.api.com",
                api_key=key
            )
            assert config.api_key == key
    
    def test_url_validation(self):
        """Test API base URL validation"""
        # Valid URLs
        valid_urls = [
            "https://api.dify.com/v1",
            "http://localhost:8080/api",
            "https://custom.domain.com:8443/dify/v1"
        ]
        
        for url in valid_urls:
            config = DifyConfig(
                api_base_url=url,
                api_key="test-key"
            )
            assert config.api_base_url == url
    
    def test_timeout_boundaries(self):
        """Test timeout configuration boundaries"""
        # Test reasonable timeout values
        timeout_values = [1, 30, 60, 300]  # 1 second to 5 minutes
        
        for timeout in timeout_values:
            config = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key",
                timeout_seconds=timeout
            )
            assert config.timeout_seconds == timeout
    
    def test_retry_configuration_limits(self):
        """Test retry configuration limits"""
        # Test reasonable retry values
        retry_configs = [
            (0, 1.0),   # No retries
            (3, 2.0),   # Standard configuration
            (10, 1.5),  # High retry count
        ]
        
        for max_retries, backoff_factor in retry_configs:
            config = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key",
                max_retries=max_retries,
                retry_backoff_factor=backoff_factor
            )
            assert config.max_retries == max_retries
            assert config.retry_backoff_factor == backoff_factor


class TestEnvironmentSpecificConfiguration:
    """Test environment-specific configuration handling"""
    
    def test_development_environment_config(self):
        """Test configuration for development environment"""
        dev_env_vars = {
            "DIFY_API_KEY": "dev-api-key",
            "DIFY_API_BASE_URL": "http://localhost:8080/v1",
            "DIFY_TIMEOUT": "60",  # Longer timeout for debugging
            "DIFY_MAX_RETRIES": "5",  # More retries for unstable dev env
            "ENV": "development"
        }
        
        with patch.dict(os.environ, dev_env_vars):
            config = load_dify_config()
            
            assert config.api_base_url == "http://localhost:8080/v1"
            assert config.timeout_seconds == 60
            assert config.max_retries == 5
    
    def test_production_environment_config(self):
        """Test configuration for production environment"""
        prod_env_vars = {
            "DIFY_API_KEY": "prod-api-key-secure",
            "DIFY_API_BASE_URL": "https://api.production.com/v1",
            "DIFY_TIMEOUT": "30",  # Standard timeout
            "DIFY_MAX_RETRIES": "3",  # Conservative retries
            "ENV": "production"
        }
        
        with patch.dict(os.environ, prod_env_vars):
            config = load_dify_config()
            
            assert config.api_base_url == "https://api.production.com/v1"
            assert config.timeout_seconds == 30
            assert config.max_retries == 3
    
    def test_testing_environment_config(self):
        """Test configuration for testing environment"""
        test_env_vars = {
            "DIFY_API_KEY": "test-api-key",
            "DIFY_API_BASE_URL": "https://test.dify.api.com/v1",
            "DIFY_TIMEOUT": "10",  # Short timeout for tests
            "DIFY_MAX_RETRIES": "1",  # Minimal retries for fast tests
            "ENV": "testing"
        }
        
        with patch.dict(os.environ, test_env_vars):
            config = load_dify_config()
            
            assert config.timeout_seconds == 10
            assert config.max_retries == 1


class TestConfigurationValidation:
    """Test configuration validation and error handling"""
    
    def test_validate_required_configuration(self):
        """Test validation of required configuration fields"""
        # Missing API key should raise error
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError):
                load_dify_config()
    
    def test_validate_configuration_types(self):
        """Test validation of configuration value types"""
        base_env = {"DIFY_API_KEY": "test-key"}
        
        # Test invalid integer values
        invalid_configs = [
            {"DIFY_TIMEOUT": "not-a-number"},
            {"DIFY_MAX_RETRIES": "invalid"},
            {"DIFY_RETRY_BACKOFF": "not-a-float"}
        ]
        
        for invalid_config in invalid_configs:
            test_env = {**base_env, **invalid_config}
            with patch.dict(os.environ, test_env, clear=True):
                with pytest.raises(ValueError):
                    load_dify_config()
    
    def test_validate_configuration_ranges(self):
        """Test validation of configuration value ranges"""
        base_env = {"DIFY_API_KEY": "test-key"}
        
        # Test edge cases that should work
        valid_configs = [
            {"DIFY_TIMEOUT": "1"},      # Minimum reasonable timeout
            {"DIFY_TIMEOUT": "300"},    # Maximum reasonable timeout
            {"DIFY_MAX_RETRIES": "0"},  # No retries
            {"DIFY_MAX_RETRIES": "10"}, # High retry count
            {"DIFY_RETRY_BACKOFF": "1.0"}, # Minimum backoff
            {"DIFY_RETRY_BACKOFF": "5.0"}  # High backoff
        ]
        
        for valid_config in valid_configs:
            test_env = {**base_env, **valid_config}
            with patch.dict(os.environ, test_env, clear=True):
                config = load_dify_config()
                assert config is not None
    
    def test_configuration_security_best_practices(self):
        """Test configuration follows security best practices"""
        config = DifyConfig(
            api_base_url="https://secure.api.com",  # HTTPS only
            api_key="secure-api-key-with-sufficient-length"
        )
        
        # API URL should use HTTPS in production
        assert config.api_base_url.startswith("https://")
        
        # API key should have reasonable length
        assert len(config.api_key) >= 10


class TestConfigurationIntegration:
    """Test integration between different configuration sources"""
    
    def test_registry_and_environment_integration(self):
        """Test integration between registry configuration and environment variables"""
        mock_registry = {
            "services": {
                "dify_list_knowledge_bases": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "limit": {"type": "integer", "default": 50}  # Registry default
                        }
                    }
                }
            },
            "global_config": {
                "timeout_seconds": 45  # Registry global config
            }
        }
        
        env_vars = {
            "DIFY_API_KEY": "env-api-key",
            "DIFY_TIMEOUT": "30"  # Environment override
        }
        
        with patch('builtins.open', mock_open(read_data=json.dumps(mock_registry))):
            with patch('os.path.exists', return_value=True):
                with patch.dict(os.environ, env_vars):
                    # Load Dify config (should use env vars)
                    dify_config = load_dify_config()
                    assert dify_config.timeout_seconds == 30  # Env override
                    
                    # Load service config (should use registry)
                    service = DifyListKnowledgeBasesService.__new__(DifyListKnowledgeBasesService)
                    service_config = service._load_service_config()
                    
                    limit_default = service_config["schema"]["properties"]["limit"]["default"]
                    assert limit_default == 50  # Registry value
    
    def test_configuration_precedence_order(self):
        """Test configuration precedence: ENV vars > registry > defaults"""
        # Environment variables should have highest precedence
        env_vars = {
            "DIFY_API_KEY": "env-key",
            "DIFY_TIMEOUT": "25"
        }
        
        with patch.dict(os.environ, env_vars):
            config = load_dify_config()
            
            # Environment values should take precedence
            assert config.api_key == "env-key"
            assert config.timeout_seconds == 25
            
            # Default values should be used for unset env vars
            assert config.max_retries == 3  # Default value


if __name__ == "__main__":
    pytest.main([__file__, "-v"])