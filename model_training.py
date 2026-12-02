"""Modelleri tekrarlı 5-fold çapraz doğrulama ile karşılaştırır ve en iyisini kaydeder.

Çalıştırma:
    python model_training.py

Çıktılar:
    model.joblib          -> Streamlit uygulamasının kullandığı tek parça sklearn Pipeline
    reports/metrics.json  -> tüm modellerin CV sonuçları
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import RepeatedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "temiz_zengin_veri.csv"
MODEL_PATH = ROOT / "model.joblib"
REPORT_DIR = ROOT / "reports"
SEED = 42

CATEGORICAL = ["Marka", "Seri", "Model", "Vites", "Yakit"]
NUMERIC = ["Yil", "Kilometre"]
FEATURES = CATEGORICAL + NUMERIC
TARGET = "Fiyat"

# Verideki 502 farklı donanımın 328'i yalnızca bir kez geçiyor. Bu kadar seyrek bir
# kategoriden model bir şey öğrenemez, sadece ezberler. En az MIN_FREQ kez geçmeyen
# değerler tek bir "nadir" sütununda toplanıyor; uygulamada görülmemiş bir değer
# gelirse de hata vermek yerine bu sütuna düşüyor.
MIN_FREQ = 5


def one_hot(min_frequency=MIN_FREQ):
    return OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=min_frequency,
                         sparse_output=False)


def log_target(regressor):
    """Fiyat sağa çarpık: log ölçekte öğrenip TL'ye geri çeviriyoruz."""
    return TransformedTargetRegressor(regressor=regressor, func=np.log1p, inverse_func=np.expm1)


def candidates() -> dict:
    linear_pre = ColumnTransformer([("cat", one_hot(), CATEGORICAL), ("num", StandardScaler(), NUMERIC)])
    tree_pre = ColumnTransformer([("cat", one_hot(), CATEGORICAL)], remainder="passthrough")
    ordinal_pre = ColumnTransformer(
        [("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                                min_frequency=MIN_FREQ), CATEGORICAL)],
        remainder="passthrough",
    )
    # İlk versiyondaki kurgu: pd.get_dummies (nadir değer gruplama yok), ham fiyat hedefi
    original_pre = ColumnTransformer([("cat", one_hot(min_frequency=None), CATEGORICAL)], remainder="passthrough")

    return {
        "Baseline: medyan fiyat": Pipeline([("pre", tree_pre), ("model", DummyRegressor(strategy="median"))]),
        "Ridge (log fiyat)": Pipeline([("pre", linear_pre), ("model", log_target(RidgeCV(alphas=np.logspace(-2, 3, 30))))]),
        "Random Forest (ilk versiyon)": Pipeline([
            ("pre", original_pre),
            ("model", RandomForestRegressor(n_estimators=200, max_depth=15, random_state=SEED, n_jobs=-1)),
        ]),
        "Random Forest (log fiyat + nadir gruplama)": Pipeline([
            ("pre", tree_pre),
            ("model", log_target(RandomForestRegressor(n_estimators=400, min_samples_leaf=2, max_features=0.5,
                                                       random_state=SEED, n_jobs=-1))),
        ]),
        "HistGradientBoosting (log fiyat)": Pipeline([
            ("pre", ordinal_pre),
            ("model", log_target(HistGradientBoostingRegressor(
                learning_rate=0.05, max_iter=500, min_samples_leaf=10, l2_regularization=1.0,
                categorical_features=list(range(len(CATEGORICAL))), random_state=SEED))),
        ]),
    }


SCORING = {
    "RMSE": "neg_root_mean_squared_error",
    "MAE": "neg_mean_absolute_error",
    "MAPE": "neg_mean_absolute_percentage_error",
    "R2": "r2",
}


def evaluate(X: pd.DataFrame, y: pd.Series) -> dict:
    cv = RepeatedKFold(n_splits=5, n_repeats=3, random_state=SEED)  # 15 farklı test seti
    results = {}
    for name, model in candidates().items():
        scores = cross_validate(model, X, y, cv=cv, scoring=SCORING, n_jobs=1)
        row = {}
        for metric in SCORING:
            vals = scores[f"test_{metric}"]
            vals = vals if metric == "R2" else -vals
            row[metric] = {"mean": round(float(vals.mean()), 4), "std": round(float(vals.std()), 4)}
        results[name] = row
        print(f"{name:<45} R2={row['R2']['mean']:.3f}±{row['R2']['std']:.3f}  "
              f"MAE={row['MAE']['mean']:,.0f} TL  MAPE={row['MAPE']['mean']:.1%}")
    return results


def main() -> None:
    df = pd.read_csv(DATA)
    X, y = df[FEATURES], df[TARGET]
    print(f"{len(df)} ilan, {df['Model'].nunique()} farklı donanım\n")

    results = evaluate(X, y)
    best = min((k for k in results if not k.startswith("Baseline")), key=lambda k: results[k]["MAE"]["mean"])

    model = candidates()[best].fit(X, y)
    joblib.dump(model, MODEL_PATH, compress=3)

    REPORT_DIR.mkdir(exist_ok=True)
    summary = {
        "veri": {"ilan": len(df), "donanim": int(df["Model"].nunique())},
        "cv": "RepeatedKFold(n_splits=5, n_repeats=3)",
        "secilen_model": best,
        "sonuclar": results,
    }
    (REPORT_DIR / "metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSeçilen model (en düşük MAE): {best} -> {MODEL_PATH.name}")


if __name__ == "__main__":
    main()
