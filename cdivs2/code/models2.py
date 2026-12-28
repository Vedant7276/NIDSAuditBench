"""CDIVS 2.0 protocol, Section 2: deployed-model wrapper for M2.
Exposes feature_importances_ (Check C), feature_names_in_ (Check A) and predict_proba
(Check G, harness). predict_proba cleans NaN/Inf to 0, applies the scaler, then the MLP.
scaler='manifest' = training-time scaler; None = no scaler (K14); a fitted scaler = K15."""
import json, numpy as np, joblib

class M2Deployed:
    def __init__(self, model_path, scaler_path, manifest_path):
        self.clf = joblib.load(model_path)
        self.scaler = joblib.load(scaler_path)
        m = json.load(open(manifest_path)); self.manifest = m
        self.feature_names_in_ = np.array(m["feature_names"], dtype=object)
        self.n_features_in_ = len(m["feature_names"])
        self.feature_importances_ = np.asarray(m["feature_importances"], dtype=float)
        self.classes_ = np.asarray(m["classes_"])
        assert list(self.clf.classes_) == list(self.classes_) == [0, 1]
    @staticmethod
    def clean(X):
        return np.nan_to_num(np.asarray(X, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    def predict_proba(self, X, scaler="manifest"):
        X = self.clean(X)
        sc = self.scaler if isinstance(scaler, str) and scaler == "manifest" else scaler
        if sc is not None: X = sc.transform(X)
        return self.clf.predict_proba(X.astype(np.float32))


class M3Deployed:
    """M3 as deployed (histogram gradient-boosted trees, no scaler). Exposes feature_importances_ (from the manifest),
    feature_names_in_, classes_ and predict_proba, which cleans NaN/Inf to 0 and casts to float32 like the training input."""
    def __init__(self, model_path, manifest_path):
        self.clf = joblib.load(model_path)
        m = json.load(open(manifest_path)); self.manifest = m
        self.feature_names_in_ = np.array(m["feature_names"], dtype=object)
        self.n_features_in_ = len(m["feature_names"])
        self.feature_importances_ = np.asarray(m["feature_importances"], dtype=float)
        self.classes_ = np.asarray(m["classes_"])
        assert list(self.clf.classes_) == list(self.classes_) == [0, 1]
    def predict_proba(self, X):
        return self.clf.predict_proba(M2Deployed.clean(X).astype(np.float32))
