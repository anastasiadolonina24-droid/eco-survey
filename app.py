import os
import json
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore
import streamlit as st
import pandas as pd
import plotly.express as px

# --- 1. ИНИЦИАЛИЗАЦИЯ FIREBASE ---
db = None  # Инициализируем переменную заранее

if not firebase_admin._apps:
    key_content = os.getenv("FIREBASE_KEY")
    
    if key_content:
        # Для Streamlit Cloud (Secrets)
        cred_dict = json.loads(key_content.strip())
        cred = credentials.Certificate(cred_dict)
    elif os.path.exists("serviceAccountKey.json"):
        # Для локального запуска
        cred = credentials.Certificate("serviceAccountKey.json")
    else:
        st.error("❌ Ошибка: Ключ Firebase не найден ни в Secrets, ни в файле!")
        st.stop()

    firebase_admin.initialize_app(cred)
    db = firestore.client()  # Теперь db будет доступна глобально

# Проверяем, что db инициализирована
if db is None:
    st.error("❌ Ошибка инициализации базы данных!")
    st.stop()

# --- 2. НАСТРОЙКА СТРАНИЦЫ ---
st.set_page_config(page_title="Опрос: Экопривычки", page_icon="♻️", layout="wide")
st.title("♻️ Экологические привычки в быту")
st.caption("Опрос анонимный. Данные используются только в учебных целях.")

# --- 3. ФОРМА ОПРОСА ---
with st.form("eco_survey"):
    col1, col2 = st.columns(2)

    with col1:
        city = st.text_input("Ваш город")
        age = st.number_input("Возраст", min_value=14, max_value=80, step=1)
        sorting = st.radio("Как часто вы сортируете мусор?", ["Всегда", "Иногда", "Редко", "Никогда"])
        transport = st.radio("Основной способ передвижения", ["Пешком / велосипед", "Общественный транспорт", "Личный авто", "Смешанно"])

    with col2:
        energy = st.multiselect("Какие привычки энергосбережения у вас есть?",
                                ["Выключаю свет", "Энергосберегающие лампы", "Отключаю технику из розетки", 
                                 "Экономлю воду", "Утепление окон", "Нет таких привычек"])
        reusable = st.multiselect("Что из этого вы используете?",
                                  ["Многоразовые сумки", "Многоразовая бутылка", "Многоразовый стакан", 
                                   "Отказ от пластика", "Ничего из этого"])
        readiness = st.slider("Готовность жить экологичнее (1-10)", 1, 10, 5)

    comment = st.text_area("Дополнительные комментарии")
    submitted = st.form_submit_button("Отправить ответ")

# --- 4. СОХРАНЕНИЕ В FIREBASE ---
if submitted:
    if not city:
        st.warning("Пожалуйста, укажите город.")
    else:
        record = {
            "city": city,
            "age": int(age),
            "sorting": sorting,
            "transport": transport,
            "energy": energy,
            "reusable": reusable,
            "readiness": int(readiness),
            "comment": comment,
            "timestamp": datetime.utcnow()
        }
        try:
            db.collection("responses").add(record)
            st.success("Спасибо! Ваш ответ сохранён.")
        except Exception as e:
            st.error(f"Ошибка сохранения: {e}")

# --- 5. АНАЛИТИКА ---
if st.checkbox("Показать аналитику (режим преподавателя)"):
    st.header("📊 Панель аналитики")
    
    try:
        docs = db.collection("responses").stream()
        data = [doc.to_dict() for doc in docs]

        if not data:
            st.info("Пока нет ответов.")
        else:
            df = pd.DataFrame(data)
            df["timestamp"] = pd.to_datetime(df["timestamp"])

            st.subheader(f"Всего ответов: {len(df)}")
            st.dataframe(df.head(20))

            c1, c2 = st.columns(2)

            with c1:
                st.subheader("Частота сортировки мусора")
                fig1 = px.histogram(df, x="sorting", title="Сортировка мусора")
                st.plotly_chart(fig1, use_container_width=True)

                st.subheader("Способ передвижения")
                fig2 = px.pie(df, names="transport", title="Транспорт")
                st.plotly_chart(fig2, use_container_width=True)

            with c2:
                st.subheader("Готовность жить экологичнее")
                fig3 = px.histogram(df, x="readiness", nbins=10, title="Распределение оценок (1-10)")
                st.plotly_chart(fig3, use_container_width=True)

                st.subheader("Средняя готовность по городам")
                by_city = df.groupby("city")["readiness"].mean().reset_index()
                fig4 = px.bar(by_city, x="city", y="readiness", title="Среднее по городам")
                st.plotly_chart(fig4, use_container_width=True)

            # Экспорт
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("Скачать данные (CSV)", csv, "eco_responses.csv", "text/csv")
    
    except Exception as e:
        st.error(f"Ошибка загрузки аналитики: {e}")
