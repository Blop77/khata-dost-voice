def pytest_configure(config):
    config.addinivalue_line("markers", "shared_names: keep the demo's two Rameshes, so a bare 'Ramesh' is ambiguous")
