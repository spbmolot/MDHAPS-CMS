# Security Tests для MDHAPS

Автоматизированные тесты безопасности на основе OWASP Top 10 и ASVS.

Тесты полностью изолированы (см. `tests/conftest.py` в корне и `conftest.py` в
этом каталоге): временная SQLite в temp-каталоге, Redis заменён на fakeredis,
тестовые секреты, Meilisearch/ClickHouse/плагины/трассировка выключены. Рабочая
`content/mdhaps.db`, внешний PostgreSQL и запущенные dev-сервисы не используются —
тесты можно гонять на любой машине, ничего не поднимая.

## 🚀 Запуск тестов

### Все security тесты

```bash
# Запуск всех security тестов
pytest tests/security/ -v

# С покрытием
pytest tests/security/ --cov=app --cov-report=html

# Только OWASP Top 10
pytest tests/security/test_owasp_top10.py -v

# Только критичные тесты
pytest tests/security/ -m critical -v
```

### По категориям

```bash
# A01: Broken Access Control
pytest tests/security/test_owasp_top10.py::TestBrokenAccessControl -v

# A02: Cryptographic Failures
pytest tests/security/test_owasp_top10.py::TestCryptographicFailures -v

# A03: Injection
pytest tests/security/test_owasp_top10.py::TestInjection -v

# A07: Authentication Failures
pytest tests/security/test_owasp_top10.py::TestAuthenticationFailures -v

# A10: SSRF
pytest tests/security/test_owasp_top10.py::TestSSRF -v
```

## 📋 OWASP Top 10 Coverage

| #   | Vulnerability                             | Tests   | Status |
| --- | ----------------------------------------- | ------- | ------ |
| A01 | Broken Access Control                     | 5 tests | ✅     |
| A02 | Cryptographic Failures                    | 3 tests | ✅     |
| A03 | Injection                                 | 5 tests | ✅     |
| A04 | Insecure Design                           | 2 tests | ✅     |
| A05 | Security Misconfiguration                 | 4 tests | ✅     |
| A06 | Vulnerable Components                     | 1 test  | ⚠️     |
| A07 | Authentication Failures                   | 6 tests | ✅     |
| A08 | Integrity Failures                        | 2 tests | ✅     |
| A09 | Logging Failures                          | 2 tests | ✅     |
| A10 | SSRF                                      | 2 tests | ✅     |
| —   | Additional (CSRF/CORS/uploads/publishing) | 5 tests | ✅     |

**Total:** 37 automated security tests

Тесты написаны против реального API (`core/api`). Где поведение системы
осознанно отличается от первоначальных предположений набора (нет
саморегистрации, аутентификация Bearer-токенами без cookie, CSP только для
`/uploads/*`, webhooks — исходящие с HMAC-подписью), это отмечено в docstring
соответствующего теста.

## 🛡️ Test Categories

### Access Control Tests

- Unauthorized access prevention
- RBAC enforcement
- IDOR prevention
- Path traversal prevention
- Ownership validation

### Injection Tests

- SQL injection prevention
- NoSQL injection prevention
- Command injection prevention
- Template injection prevention
- XSS prevention

### Authentication Tests

- Password strength enforcement
- Rate limiting
- Session management
- JWT validation
- Weak credential rejection

### Cryptography Tests

- Secure password hashing
- HTTPS enforcement
- Sensitive data protection

### Configuration Tests

- Security headers validation
- Debug mode disabled
- Server version exposure
- Default credentials

### SSRF Tests

- Internal URL blocking
- Protocol validation
- Private network prevention

## 📊 Running Reports

### HTML Report

```bash
pytest tests/security/ --html=reports/security-report.html --self-contained-html
```

### JUnit XML (для CI/CD)

```bash
pytest tests/security/ --junitxml=reports/security-junit.xml
```

### Coverage Report

```bash
pytest tests/security/ --cov=app --cov-report=term-missing --cov-report=html:reports/coverage
```

## 🔧 CI/CD Integration

### GitHub Actions

Набор подключён к основному workflow: job `security` в
`.github/workflows/ci.yml` ставит зависимости из `core/api/requirements-dev.txt`
и запускает `python -m pytest tests/security -v` из корня репозитория на каждый
push и pull request. Внешние services (Redis, Meilisearch, ClickHouse) ему не
нужны — тесты полностью изолированы, поэтому job их не поднимает.

При локальной проверке перед push достаточно того же запуска из корня:

```bash
python -m pytest tests/security -v
```

## 🎯 Best Practices

### Writing Security Tests

1. **Always test negative cases**

   ```python
   def test_unauthorized_access(client):
       response = client.get("/api/admin/users")
       assert response.status_code == 401  # Should be denied
   ```

2. **Test with malicious payloads**

   ```python
   malicious_inputs = [
       "' OR '1'='1",
       "<script>alert(1)</script>",
       "../../../etc/passwd"
   ]
   ```

3. **Verify error handling**

   ```python
   # Should not expose sensitive info
   assert "password" not in response.text.lower()
   assert "traceback" not in response.text.lower()
   ```

4. **Test authentication bypass**
   ```python
   def test_jwt_tampering(client):
       # Create invalid token
       invalid_token = "eyJ...tampered"
       response = client.get("/api/users/me",
           headers={"Authorization": f"Bearer {invalid_token}"})
       assert response.status_code == 401
   ```

## 🔍 Manual Testing

Проводите проверки на своём изолированном стенде. В командах ниже замените `site.example.com` на адрес стенда.

### Penetration Testing

- [ ] OWASP ZAP automated scan
- [ ] Burp Suite manual testing
- [ ] Nikto web server scan

### Dependency Scanning

```bash
# Check for known vulnerabilities
pip-audit

# Or use safety
safety check

# npm packages
npm audit
```

### SSL/TLS Testing

```bash
# Test SSL configuration
sslscan site.example.com

# Or use testssl.sh
./testssl.sh site.example.com
```

### Security Headers

```bash
# Check security headers
curl -I https://site.example.com

# Or use online tool
# https://securityheaders.com/
```

## 📚 Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)
- [OWASP Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [CWE Top 25](https://cwe.mitre.org/top25/)

## 🚨 Security Issues

Соблюдайте [политику безопасности](../../SECURITY.ru.md). Используйте закрытую форму GitHub, если она доступна, или запросите у владельца репозитория приватный канал связи. Исключите пароли, токены, данные клиентов и дампы. Не публикуйте подробности в открытых задачах и запросах на слияние.
