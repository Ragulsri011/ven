from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_and_dataset():
    assert client.get('/api/health').status_code == 200
    data = client.get('/api/market-data').json()
    assert len(data['data']) >= 30
    assert 'synthetic' in data['notice'].lower()


def test_all_modules_run_monte_carlo_and_export():
    for module in ('market', 'financial', 'risk'):
        response = client.post(f'/api/simulate/{module}', json={
            'idea': 'Test venture', 'iterations': 1000
        })
        assert response.status_code == 200
        result = response.json()
        assert result['module'] == module
        assert len(result['points']) > 0
        assert len(result['monthly_projection']) == 12
        assert len(result['sensitivity']) == 4
        assert client.get(f"/api/simulations/{result['id']}").status_code == 200
        assert client.get(f"/api/simulations/{result['id']}/csv").status_code == 200
