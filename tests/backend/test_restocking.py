"""Tests for the restocking recommendation and order endpoints."""
import pytest


class TestRestockingRecommendations:
    """Tests for GET /api/restocking/recommendations"""

    def test_default_budget(self, client):
        """Default budget returns valid recommendations."""
        response = client.get("/api/restocking/recommendations")
        assert response.status_code == 200
        data = response.json()
        assert "budget" in data
        assert "total_spent" in data
        assert "remaining_budget" in data
        assert "recommendations" in data
        assert isinstance(data["recommendations"], list)
        # Budget accounting must balance
        assert round(data["total_spent"] + data["remaining_budget"], 2) == data["budget"]

    def test_custom_budget(self, client):
        """Custom budget constrains total spending."""
        response = client.get("/api/restocking/recommendations?budget=500")
        assert response.status_code == 200
        data = response.json()
        assert data["budget"] == 500.0
        assert data["total_spent"] <= 500.0

    def test_large_budget_covers_all_items(self, client):
        """A large enough budget should fully cover all items with positive demand gap."""
        response = client.get("/api/restocking/recommendations?budget=100000")
        assert response.status_code == 200
        data = response.json()
        # Every recommendation should have quantity == demand_gap (fully filled)
        for rec in data["recommendations"]:
            assert rec["recommended_quantity"] == rec["demand_gap"]

    def test_tiny_budget(self, client):
        """Very small budget still returns a valid response without overspending."""
        response = client.get("/api/restocking/recommendations?budget=1")
        assert response.status_code == 200
        data = response.json()
        assert data["total_spent"] <= 1.0

    def test_sorted_by_demand_gap(self, client):
        """Recommendations are ordered by demand gap descending."""
        response = client.get("/api/restocking/recommendations?budget=100000")
        data = response.json()
        gaps = [r["demand_gap"] for r in data["recommendations"]]
        assert gaps == sorted(gaps, reverse=True)

    def test_no_negative_gap_items(self, client):
        """Items with decreasing demand (negative gap) must not appear."""
        response = client.get("/api/restocking/recommendations?budget=100000")
        data = response.json()
        skus = [r["item_sku"] for r in data["recommendations"]]
        # MTR-304 has forecasted < current (negative gap), should be excluded
        assert "MTR-304" not in skus
        for rec in data["recommendations"]:
            assert rec["demand_gap"] > 0

    def test_recommendation_fields(self, client):
        """Each recommendation has the expected fields."""
        response = client.get("/api/restocking/recommendations?budget=100000")
        data = response.json()
        assert len(data["recommendations"]) > 0
        for rec in data["recommendations"]:
            assert "item_sku" in rec
            assert "item_name" in rec
            assert "demand_gap" in rec
            assert "recommended_quantity" in rec
            assert "unit_cost" in rec
            assert "total_cost" in rec
            assert "trend" in rec
            # total_cost should equal quantity * unit_cost
            assert rec["total_cost"] == round(rec["recommended_quantity"] * rec["unit_cost"], 2)


class TestRestockingOrders:
    """Tests for POST and GET /api/restocking/orders"""

    def test_submit_order(self, client):
        """POST creates an order and returns it with correct structure."""
        payload = {
            "budget": 5000,
            "items": [
                {"item_sku": "WDG-001", "item_name": "Industrial Widget Type A", "quantity": 10, "unit_cost": 24.50}
            ]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["order_number"].startswith("RST-")
        assert data["status"] == "Processing"
        assert data["lead_time_days"] == 7
        assert "expected_delivery" in data
        assert "order_date" in data
        assert data["total_value"] == 245.0

    def test_get_submitted_orders(self, client):
        """GET returns previously submitted orders."""
        # Submit one first
        payload = {
            "budget": 1000,
            "items": [{"item_sku": "GSK-203", "item_name": "High-Temperature Gasket", "quantity": 5, "unit_cost": 8.75}]
        }
        client.post("/api/restocking/orders", json=payload)

        response = client.get("/api/restocking/orders")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1


class TestDemandForecastUnitCost:
    """Verify the demand forecast data includes unit_cost."""

    def test_demand_has_unit_cost(self, client):
        """DemandForecast model now includes unit_cost for all items."""
        response = client.get("/api/demand")
        assert response.status_code == 200
        data = response.json()
        for item in data:
            assert "unit_cost" in item
            assert isinstance(item["unit_cost"], (int, float))
            assert item["unit_cost"] > 0
