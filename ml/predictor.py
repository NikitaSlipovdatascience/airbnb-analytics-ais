import numpy as np
import pandas as pd
from catboost import CatBoostRegressor, Pool

class PriceEstimator:
    def __init__(self, model_path="data/price_model.cbm"):
        self.model = CatBoostRegressor()
        self.model.load_model(model_path)
        self.cat_features = ["district", "neighborhood", "room_type"]
        self.text_features = ["name"]
        self.feature_names = [
            "district", "neighborhood", "room_type", "name",
            "distance_to_center", "minimum_nights", "number_of_reviews",
            "reviews_per_month", "has_reviews", "name_length"
        ]

    @staticmethod
    def calculate_distance(lat, lon, center_lat=40.7580, center_lon=-73.9855):
        r = 6371.0
        lat1, lon1 = np.radians(lat), np.radians(lon)
        lat2, lon2 = np.radians(center_lat), np.radians(center_lon)
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
        return r * 2 * np.arcsin(np.sqrt(a))

    def _build_dataframe(self, prop):
        row = {
            "district": prop.district,
            "neighborhood": prop.neighborhood,
            "room_type": prop.room_type,
            "name": prop.name,
            "distance_to_center": prop.distance_to_center,
            "minimum_nights": prop.minimum_nights,
            "number_of_reviews": prop.number_of_reviews,
            "reviews_per_month": prop.reviews_per_month,
            "has_reviews": 1 if prop.number_of_reviews > 0 else 0,
            "name_length": len(prop.name)
        }
        return pd.DataFrame([row])[self.feature_names]

    def predict_price(self, prop):
        df = self._build_dataframe(prop)
        pool = Pool(data=df, cat_features=self.cat_features, text_features=self.text_features)
        pred = self.model.predict(pool)[0]
        return round(float(pred), 2)

    def explain_prediction(self, prop):
        df = self._build_dataframe(prop)
        pool = Pool(data=df, cat_features=self.cat_features, text_features=self.text_features)
        shap_vals = self.model.get_feature_importance(pool, type="ShapValues")[0]
        base_value = round(float(shap_vals[-1]), 2)
        contributions = {
            name: round(float(val), 2)
            for name, val in zip(self.feature_names, shap_vals[:-1])
        }
        return {"base_price": base_value, "contributions": contributions}

