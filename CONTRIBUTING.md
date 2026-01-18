# Contributing to RootLift

Thank you for your interest in contributing to RootLift! This document provides guidelines and information for contributors.

## Code of Conduct

Please be respectful and constructive in all interactions. We welcome contributors of all experience levels.

## Getting Started

### Development Setup

1. **Fork and clone the repository**
   ```bash
   git clone https://github.com/YOUR_USERNAME/rootlift.git
   cd rootlift
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/macOS
   venv\Scripts\activate     # Windows
   ```

3. **Install development dependencies**
   ```bash
   pip install -e ".[dev]"
   ```

4. **Verify setup**
   ```bash
   pytest
   ruff check src/
   mypy src/
   ```

### Project Structure

```
rootlift/
├── src/rootlift/          # Main source code
│   ├── backends/          # Transfer backends (paramiko, rsync)
│   ├── cli/               # Click CLI commands
│   ├── config/            # Configuration loading/parsing
│   ├── credentials/       # Credential management
│   ├── logging/           # Logging and formatters
│   ├── notifications/     # Webhook notifications
│   ├── retry/             # Retry logic
│   ├── ssh/               # SSH connection handling
│   ├── transfer/          # Transfer engine
│   └── utils/             # Utility functions
├── tests/                 # Test suite
│   ├── unit/              # Unit tests
│   ├── integration/       # Integration tests
│   └── e2e/               # End-to-end tests
└── docs/                  # Documentation
```

## Making Changes

### Branch Naming

Use descriptive branch names:
- `feature/add-sftp-backend`
- `fix/connection-timeout-handling`
- `docs/update-readme`
- `refactor/credential-resolver`

### Commit Messages

Follow conventional commit format:
```
type(scope): description

[optional body]

[optional footer]
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `refactor`: Code refactoring
- `test`: Adding/updating tests
- `chore`: Maintenance tasks

Examples:
```
feat(backends): add SFTP backend support
fix(retry): handle connection reset errors
docs(readme): add CI/CD examples
```

### Code Style

We use:
- **Ruff** for linting and formatting
- **MyPy** for type checking
- **Black-compatible** formatting (via Ruff)

Run before committing:
```bash
ruff check src/ --fix
ruff format src/
mypy src/
```

### Type Hints

All public functions and methods must have type hints:

```python
def fetch_file(
    self,
    remote_path: str,
    local_path: str,
    progress_callback: Optional[ProgressCallback] = None,
) -> TransferResult:
    """
    Fetch a file from remote host.

    Args:
        remote_path: Path on remote server
        local_path: Local destination path
        progress_callback: Optional progress callback

    Returns:
        TransferResult with transfer details

    Raises:
        TransferError: If transfer fails
    """
    ...
```

### Testing

#### Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=rootlift --cov-report=html

# Specific test file
pytest tests/unit/test_backends.py

# Specific test
pytest tests/unit/test_backends.py::test_paramiko_fetch

# By marker
pytest -m unit        # Unit tests only
pytest -m integration # Integration tests
pytest -m "not slow"  # Skip slow tests
```

#### Writing Tests

- Place unit tests in `tests/unit/`
- Place integration tests in `tests/integration/`
- Use fixtures for common setup
- Mock external dependencies
- Aim for >80% code coverage

Example test:
```python
import pytest
from unittest.mock import Mock, patch
from rootlift.backends.paramiko_backend import ParamikoBackend

class TestParamikoBackend:
    @pytest.fixture
    def backend(self):
        return ParamikoBackend(
            host="test.example.com",
            user="testuser",
            key_path="~/.ssh/test_key",
        )

    def test_connect_success(self, backend):
        with patch.object(backend, '_client') as mock_client:
            mock_client.connect.return_value = None
            backend.connect()
            mock_client.connect.assert_called_once()

    def test_fetch_file_not_found(self, backend):
        with patch.object(backend, 'path_exists', return_value=False):
            with pytest.raises(FileNotFoundError):
                backend.fetch_file("/nonexistent", "./local")
```

## Pull Request Process

1. **Create a feature branch**
   ```bash
   git checkout -b feature/your-feature
   ```

2. **Make your changes**
   - Write code
   - Add tests
   - Update documentation

3. **Run quality checks**
   ```bash
   pytest
   ruff check src/
   mypy src/
   ```

4. **Commit your changes**
   ```bash
   git add .
   git commit -m "feat(scope): description"
   ```

5. **Push to your fork**
   ```bash
   git push origin feature/your-feature
   ```

6. **Create a Pull Request**
   - Fill out the PR template
   - Link related issues
   - Request review

### PR Checklist

- [ ] Tests pass locally
- [ ] Code follows style guidelines
- [ ] Type hints added for new code
- [ ] Documentation updated
- [ ] Commit messages follow convention
- [ ] No merge conflicts

## Reporting Issues

### Bug Reports

Include:
- RootLift version (`rootlift --version`)
- Python version
- Operating system
- Steps to reproduce
- Expected vs actual behavior
- Error messages/logs

### Feature Requests

Include:
- Use case description
- Proposed solution
- Alternative solutions considered
- Willingness to implement

## Development Tips

### Testing SSH Locally

Use Docker to create a test SSH server:

```bash
docker run -d \
  --name ssh-test \
  -p 2222:22 \
  -e SSH_USERS="test:test" \
  panubo/sshd

# Test connection
ssh -p 2222 test@localhost
```

### Debugging

Enable debug logging:
```bash
rootlift fetch -H host -r /path --log-level debug
```

Or in code:
```python
import logging
logging.getLogger("rootlift").setLevel(logging.DEBUG)
```

### Common Issues

**Import errors during development:**
```bash
pip install -e .  # Reinstall in editable mode
```

**Test SSH key permissions:**
```bash
chmod 600 ~/.ssh/test_key
```

## Questions?

- Open a GitHub issue
- Check existing issues and discussions

Thank you for contributing!
