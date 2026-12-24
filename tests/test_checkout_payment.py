from app import app


def test_place_order_accepts_payment_method():
    client = app.test_client()
    response = client.post(
        '/place_order',
        json={
            'items': [{'name': 'Hot Chocolate', 'quantity': 1, 'price': 110}],
            'total_price': 110,
            'address': 'Test address',
            'payment_method': 'PayPal'
        }
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['success'] is True
    assert payload['payment_method'] == 'PayPal'
