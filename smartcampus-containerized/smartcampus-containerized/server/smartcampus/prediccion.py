from threading import RLock
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from . import database
from .config import settings


_model_lock = RLock()
_model_cache = None


def generate_simulated_dataset():
    rng = np.random.default_rng(42)
    rows = []
    faculties = [row[0] for row in database.FACULTADES_SEED]
    start = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=settings.simulated_days)
    for faculty in faculties:
        has_generator = faculty in {"Medicina Tropical", "Rectorado"}
        for day in range(settings.simulated_days):
            for hour in range(24):
                timestamp = start + pd.Timedelta(days=day, hours=hour)
                probability = 0.22 if 14 <= hour <= 18 else 0.035
                if timestamp.dayofweek >= 5:
                    probability *= 0.35
                future_cut = rng.random() < probability
                if future_cut:
                    voltage = max(float(rng.normal(5.5, 2.0)), 0.0)
                    current = max(float(rng.normal(0.25, 0.12)), 0.0)
                    voltage_variance = float(rng.uniform(1.1, 4.5))
                else:
                    voltage = max(float(rng.normal(12.0, 0.35)), 0.0)
                    current = max(float(rng.normal(0.8, 0.2)), 0.0)
                    voltage_variance = float(rng.uniform(0.01, 0.35))
                rows.append({
                    "facultad": faculty,
                    "hora": hour,
                    "dia_semana": int(timestamp.dayofweek),
                    "voltaje": voltage,
                    "corriente": current,
                    "varianza_voltaje": voltage_variance,
                    "generador_activo": int(future_cut and has_generator),
                    "corte": int(future_cut),
                })
    return pd.DataFrame(rows)


def prepare_features(df):
    encoded = pd.get_dummies(df["facultad"], prefix="fac")
    numeric = df[["hora", "dia_semana", "voltaje", "corriente", "varianza_voltaje", "generador_activo"]]
    return pd.concat([numeric, encoded], axis=1)


def build_real_dataset():
    rows = database.get_full_history()
    if len(rows) < settings.model_min_real_rows:
        return None
    df = pd.DataFrame(rows)
    df["fecha_hora"] = pd.to_datetime(df["fecha_hora"], utc=True, errors="coerce")
    df = df.dropna(subset=["fecha_hora"])
    df = df.sort_values(["facultad_id", "fecha_hora"])
    df["hora"] = df["fecha_hora"].dt.hour
    df["dia_semana"] = df["fecha_hora"].dt.dayofweek
    df["facultad"] = df["facultad_nombre"]
    df["varianza_voltaje"] = df.groupby("facultad_id")["voltaje"].transform(lambda s: s.rolling(5, min_periods=1).std().fillna(0))
    df["corte"] = df.groupby("facultad_id")["estado"].shift(-1).eq(0).astype(int)
    df = df.dropna(subset=["corte"])
    if df["corte"].nunique() < 2:
        return None
    return df


def train_model():
    real_df = build_real_dataset()
    df = real_df if real_df is not None else generate_simulated_dataset()
    x = prepare_features(df)
    y = df["corte"].astype(int)
    model = RandomForestClassifier(n_estimators=180, max_depth=9, min_samples_leaf=2, random_state=42, class_weight="balanced")
    model.fit(x, y)
    data = {"modelo": model, "columnas": list(x.columns)}
    settings.model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(data, settings.model_path)
    return data


def load_model():
    global _model_cache
    with _model_lock:
        if _model_cache is not None:
            return _model_cache
        if settings.model_path.exists():
            try:
                _model_cache = joblib.load(settings.model_path)
                return _model_cache
            except Exception:
                settings.model_path.unlink(missing_ok=True)
        _model_cache = train_model()
        return _model_cache


def predict_risk(facultad, hora, dia_semana, voltaje, corriente, varianza_voltaje, generador_activo):
    data = load_model()
    model = data["modelo"]
    columns = data["columnas"]
    row = {column: 0 for column in columns}
    row["hora"] = int(hora)
    row["dia_semana"] = int(dia_semana)
    row["voltaje"] = max(float(voltaje), 0.0)
    row["corriente"] = max(float(corriente), 0.0)
    row["varianza_voltaje"] = max(float(varianza_voltaje), 0.0)
    row["generador_activo"] = int(bool(generador_activo))
    faculty_column = f"fac_{facultad}"
    if faculty_column in row:
        row[faculty_column] = 1
    x = pd.DataFrame([row])[columns]
    probabilities = model.predict_proba(x)[0]
    classes = list(model.classes_)
    if 1 not in classes:
        return 0.0
    return float(probabilities[classes.index(1)])
