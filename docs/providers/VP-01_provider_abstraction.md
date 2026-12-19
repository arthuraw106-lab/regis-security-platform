# VP-01: Provider Abstraction Verification

## Objective
Verify that the provider abstraction layer correctly standardizes interactions across different LLM providers (OpenAI, Anthropic, Gemini, 9router, OpenAI-compatible) and supports pluggable provider implementations.

## Test Criteria

### 1. Interface Conformance
- [ ] All built-in providers implement the `Provider` protocol
- [ ] `list_models()` returns `list[ModelInfo]` with correct metadata
- [ ] `chat_completion()` accepts `ChatCompletionRequest` and returns `ChatCompletionResponse`
- [ ] `chat_completion_stream()` yields `ChatCompletionChunk` objects
- [ ] `health_check()` returns `bool` indicating provider availability
- [ ] `close()` properly releases HTTP client resources

### 2. Request/Response Normalization
- [ ] Messages normalized to `ChatMessage` format (system/user/assistant/tool roles)
- [ ] Tools/functions converted to provider-specific format
- [ ] Streaming chunks parsed into unified `ChatCompletionChunk`
- [ ] Usage tokens tracked consistently across providers
- [ ] Finish reasons mapped to standard values

### 3. Error Handling
- [ ] `AuthenticationError` for 401 responses
- [ ] `RateLimitError` for 429 with `retry_after`
- [ ] `ProviderUnavailableError` for 5xx/circuit open
- [ ] `ProviderError` for other failures with `retryable` flag
- [ ] Errors include provider ID and status code

### 4. Configuration
- [ ] `ProviderConfig` supports all required fields (id, name, type, base_url, api_key, models, timeout, retries, weight, headers)
- [ ] Provider-specific headers merged correctly
- [ ] Custom providers can be registered via `ProviderType.CUSTOM`

### 5. Provider Implementations
| Provider | Chat | Completion | Embedding | Streaming | Tools |
|----------|------|------------|-----------|-----------|-------|
| OpenAI | ✓ | ✓ | ✓ | ✓ | ✓ |
| Anthropic | ✓ | ✓ | ✗ | ✓ | ✓ |
| Gemini | ✓ | ✓ | ✓ | ✓ | ✓ |
| 9router | ✓ | ✓ | ✓ | ✓ | ✓ |
| OpenAI-compatible | ✓ | ✓ | ✓ | ✓ | ✓ |

## Verification Method
Run `tests/test_gateway.py::test_provider_interface` and provider-specific tests.

## Status
- [x] Interface defined in `regis/providers/__init__.py`
- [x] BaseProvider with common HTTP logic
- [x] OpenAI provider (`regis/providers/openai.py`)
- [x] Anthropic provider (`regis/providers/anthropic.py`)
- [x] Gemini provider (`regis/providers/gemini.py`)
- [x] 9router provider (`regis/providers/ninerouter.py`)
- [x] OpenAI-compatible provider (`regis/providers/openai_compat.py`)
- [ ] Automated conformance tests