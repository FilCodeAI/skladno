# -*- coding: utf-8 -*-
"""
Обучение ранжировщика исправлений — по методике курса (занятия 7–9).

Что изменилось против первой версии:

  * валидация не «один отложенный кусок», а StratifiedGroupKFold на пять
    фолдов, причём группа — само слово: кандидаты одного слова не попадают
    одновременно в обучение и проверку (иначе утечка);
  * сравнение моделей, как в занятии 9: логистическая регрессия, дерево,
    случайный лес и градиентный бустинг на одних и тех же фолдах;
  * метрики курса: ROC-AUC, F1, log-loss, precision и recall — и на уровне
    пары «слово-кандидат», и на уровне решения «правим слово или нет»;
  * важность признаков: коэффициенты линейной модели и importances леса;
  * порог подбирается по цене ошибки: пропустить опечатку дешевле, чем
    испортить правильное слово.

Запуск:  python ml/train.py
"""

import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (f1_score, log_loss, precision_score, recall_score,
                             roc_auc_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

import ml_rank                   # noqa: E402
import slovar                    # noqa: E402

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ПУТЬ_МОДЕЛИ = os.path.join(КОРЕНЬ, "ml", "model.json")

РЯДЫ = ["йцукенгшщзхъ", "фывапролджэ", "ячсмитьбю"]
СОСЕДИ = {}
for ряд in РЯДЫ:
    for i, буква in enumerate(ряд):
        набор = СОСЕДИ.setdefault(буква, set())
        if i > 0:
            набор.add(ряд[i - 1])
        if i + 1 < len(ряд):
            набор.add(ряд[i + 1])

ГЛАСНЫЕ = "аеиоуыэюя"
ПУТАНИЦА = {"а": "о", "о": "а", "е": "и", "и": "е", "я": "е", "ы": "и"}

# Цена ошибок: испортить правильное слово дороже, чем пропустить опечатку.
ЦЕНА_ЛИШНЕЙ_ПРАВКИ = 5
ЦЕНА_ПРОПУСКА = 1


def сломать(слово, rng):
    """Одна реалистичная ошибка набора. Возвращает None, если не вышло."""
    буквы = list(слово)
    ход = rng.choices(
        ["сосед", "перестановка", "двойная", "пропуск", "вставка", "гласная"],
        weights=[34, 20, 14, 14, 9, 9],
    )[0]
    гласные_места = [i for i, б in enumerate(буквы) if б in ГЛАСНЫЕ]

    if ход == "сосед":
        места = [i for i, б in enumerate(буквы) if б in СОСЕДИ]
        if not места:
            return None
        i = rng.choice(места)
        буквы[i] = rng.choice(sorted(СОСЕДИ[буквы[i]]))
    elif ход == "перестановка":
        if len(буквы) < 4:
            return None
        i = rng.randrange(len(буквы) - 1)
        буквы[i], буквы[i + 1] = буквы[i + 1], буквы[i]
    elif ход == "двойная":
        if len(буквы) < 5:
            return None
        i = rng.randrange(1, len(буквы) - 1)
        буквы.insert(i, буквы[i])
    elif ход == "пропуск":
        if len(буквы) < 5:
            return None
        i = rng.randrange(1, len(буквы) - 1)
        del буквы[i]
    elif ход == "вставка":
        if len(буквы) < 4:
            return None
        i = rng.randrange(1, len(буквы) - 1)
        буквы.insert(i, rng.choice(ГЛАСНЫЕ))
    else:
        if not гласные_места:
            return None
        i = rng.choice(гласные_места)
        буквы[i] = ПУТАНИЦА.get(буквы[i], "о")

    ломаное = "".join(буквы)
    if ломаное == слово or not ломаное.isalpha():
        return None
    return ломаное


def пары_признаков(слово, кандидаты):
    """Векторы признаков для всех кандидатов одного слова."""
    доли = {к: slovar.доля(к) for к in кандидаты}
    лучшая = max(доли.values()) if доли else 1e-9
    порядок = sorted(кандидаты, key=lambda к: (-доли[к], к))
    ранг = {к: i for i, к in enumerate(порядок)}
    итог = []
    for кандидат, даль in кандидаты.items():
        вектор = ml_rank.признаки(
            слово, кандидат, даль,
            slovar.расстояние(слово, кандидат.lower()),
            доли[кандидат], лучшая, ранг[кандидат],
            None, slovar.скелет, lambda a, b: slovar.расстояние(a, b),
        )
        итог.append((вектор, кандидат))
    return итог


def собрать(слова, rng, сколько):
    """Список (слово_с_ошибкой, {кандидат: даль}, правильное)."""
    примеры = []
    сделано = 0
    for слово in слова:
        if сделано >= сколько:
            break
        if len(слово) < 5:
            continue
        число_ошибок = 1 if rng.random() > 0.12 else 2
        ломаное = слово
        for _ in range(число_ошибок):
            вариант = сломать(ломаное, rng)
            if вариант is None:
                break
            ломаное = вариант
        if ломаное == слово or slovar.известно(ломаное):
            continue
        кандидаты = slovar._кандидаты(ломаное)
        кандидаты.pop(ломаное, None)
        if слово not in кандидаты:
            continue
        примеры.append((ломаное, кандидаты, слово))
        сделано += 1
    return примеры


def матрица(примеры):
    """X, y, группы и индексы строк по примерам — для оценки решений."""
    X, y, группы, границы = [], [], [], []
    for слово, кандидаты, правильное in примеры:
        начало = len(X)
        for вектор, кандидат in пары_признаков(слово, кандидаты):
            X.append(вектор)
            y.append(1 if кандидат == правильное else 0)
            группы.append(слово)
        границы.append((начало, len(X), правильное))
    return np.array(X), np.array(y), группы, границы


def метрики_пар(y_true, proba):
    предсказано = (proba >= 0.5).astype(int)
    return {
        "auc": roc_auc_score(y_true, proba),
        "log_loss": log_loss(y_true, proba),
        "f1": f1_score(y_true, предсказано, zero_division=0),
        "precision": precision_score(y_true, предсказано, zero_division=0),
        "recall": recall_score(y_true, предсказано, zero_division=0),
    }


def порядки_кандидатов(примеры):
    """Порядок кандидатов в матрице — считается один раз, а не на каждый порог."""
    return [[к for _, к in пары_признаков(слово, кандидаты)]
            for слово, кандидаты, _ in примеры]


def оценить_решения(примеры, proba, границы, порядки, порог):
    верно = лишних = пропусков = 0
    for номер, (начало, конец, правильное) in enumerate(границы):
        порядок = порядки[номер]
        кусок = proba[начало:конец]
        if len(кусок) == 0:
            пропусков += 1
            continue
        лучший = int(np.argmax(кусок))
        if кусок[лучший] < порог:
            пропусков += 1
            continue
        if порядок[лучший] == правильное:
            верно += 1
        else:
            лишних += 1
    всего = len(примеры)
    return {
        "всего": всего,
        "исправлено_верно": верно,
        "лишних_правок": лишних,
        "пропущено": пропусков,
        "точность": round(верно / max(верно + лишних, 1), 4),
        "полнота": round(верно / max(всего, 1), 4),
        "цена": ЦЕНА_ЛИШНЕЙ_ПРАВКИ * лишних + ЦЕНА_ПРОПУСКА * пропусков,
    }


def подобрать_порог(примеры, proba, границы, порядки):
    """Порог, при котором суммарная цена ошибок минимальна."""
    лучший = None
    таблица = []
    for порог in [x / 100 for x in range(30, 96, 2)]:
        итог = оценить_решения(примеры, proba, границы, порядки, порог)
        таблица.append((порог, итог["цена"], итог["точность"], итог["полнота"]))
        if лучший is None or итог["цена"] < лучший[1]:
            лучший = (порог, итог["цена"], итог["точность"], итог["полнота"])
    return лучший, таблица


def основная():
    if not slovar.готов():
        print("нет словаря slova-ru.txt")
        return 1

    случайно = random.Random(20261213)
    слова = sorted(slovar.СЛОВА)
    частота = sorted(((слово, slovar.доля(слово)) for слово in слова),
                     key=lambda п: -п[1])[:14000]
    случайно.shuffle(частота)
    выборка = [слово for слово, _ in частота[:7000]]

    print("собираю примеры…")
    примеры = собрать(выборка, случайно, 6500)
    print(f"примеров: {len(примеры)}")

    X, y, группы, границы = матрица(примеры)
    print(f"пар «слово-кандидат»: {len(X)}, положительных: {int(y.sum())}")

    фолды = list(StratifiedGroupKFold(n_splits=5, shuffle=True,
                                      random_state=42).split(X, y, группы))

    модели = {
        "логистическая регрессия": lambda: make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=3000, C=1.0,
                                                 class_weight="balanced")),
        "дерево (глубина 6)": lambda: DecisionTreeClassifier(
            max_depth=6, class_weight="balanced", random_state=0),
        "случайный лес (200)": lambda: RandomForestClassifier(
            n_estimators=200, max_depth=10, min_samples_leaf=2,
            class_weight="balanced", random_state=0, n_jobs=-1),
        "градиентный бустинг": lambda: HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.1, random_state=0),
    }

    итоги = {}
    for имя, фабрика in модели.items():
        собранные = {"auc": [], "log_loss": [], "f1": [], "precision": [], "recall": []}
        for обучение, проверка in фолды:
            модель = фабрика()
            модель.fit(X[обучение], y[обучение])
            proba = модель.predict_proba(X[проверка])[:, 1]
            for ключ, значение in метрики_пар(y[проверка], proba).items():
                собранные[ключ].append(значение)
        итоги[имя] = {ключ: float(np.mean(значения))
                      for ключ, значения in собранные.items()}
        print(f"{имя:28s} AUC {итоги[имя]['auc']:.4f}  "
              f"F1 {итоги[имя]['f1']:.4f}  log-loss {итоги[имя]['log_loss']:.4f}")

    # Итоговая модель — логистическая регрессия: её веса переносятся
    # в Python, Kotlin и Swift без библиотек. Деревья и лес оставляем
    # в отчёте как сравнение.
    итоговая = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000, C=1.0, class_weight="balanced"))
    итоговая.fit(X, y)
    линейная = итоговая.named_steps["logisticregression"]
    # Веса переводим обратно в исходный масштаб признаков: scaler вычитал
    # среднее и делил на отклонение, значит коэффициент делится на sigma.
    sigma = итоговая.named_steps["standardscaler"].scale_
    веса = (линейная.coef_[0] / sigma).tolist()
    смещение = float(линейная.intercept_[0] - np.sum(
        линейная.coef_[0] * итоговая.named_steps["standardscaler"].mean_ / sigma))

    # Порог по цене ошибки — на свёрнутых предсказаниях (out-of-fold),
    # иначе порог подгонялся бы под обучающие данные.
    oof = np.zeros(len(y))
    for обучение, проверка in фолды:
        модель = make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=3000, C=1.0, class_weight="balanced"))
        модель.fit(X[обучение], y[обучение])
        oof[проверка] = модель.predict_proba(X[проверка])[:, 1]
    порядки = порядки_кандидатов(примеры)
    лучший, таблица = подобрать_порог(примеры, oof, границы, порядки)
    print(f"порог по цене: {лучший[0]:.2f} — цена {лучший[1]}, "
          f"точность {лучший[2]}, полнота {лучший[3]}")

    важность = sorted(zip(ml_rank.ПРИЗНАКИ, веса), key=lambda п: -abs(п[1]))
    print("важность признаков (линейная модель):")
    for имя, вес in важность:
        print(f"  {имя:18s} {вес:+.3f}")

    модель_json = {
        "веса": веса,
        "смещение": смещение,
        "порог": лучший[0],
        "метрики": {
            "фолдов": 5,
            "сравнение": итоги,
            "порог_по_цене": {
                "порог": лучший[0],
                "цена": лучший[1],
                "точность": лучший[2],
                "полнота": лучший[3],
            },
            "важность": [[имя, round(вес, 4)] for имя, вес in важность],
        },
        "обучение": {
            "слов": len(выборка),
            "примеров": len(примеры),
            "пар": len(X),
            "дата": "2026-12-13",
        },
    }
    os.makedirs(os.path.dirname(ПУТЬ_МОДЕЛИ), exist_ok=True)
    with open(ПУТЬ_МОДЕЛИ, "w", encoding="utf-8") as файл:
        json.dump(модель_json, файл, ensure_ascii=False, indent=2)

    with open(os.path.join(КОРЕНЬ, "ml", "порог.csv"), "w", encoding="utf-8") as файл:
        файл.write("порог,цена,точность,полнота\n")
        for строка in таблица:
            файл.write(",".join(str(з) for з in строка) + "\n")

    print("сохранено:", ПУТЬ_МОДЕЛИ)
    return 0


if __name__ == "__main__":
    raise SystemExit(основная())
