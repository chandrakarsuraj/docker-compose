import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://api:8000").rstrip("/")

st.set_page_config(page_title="Simple Q&A", page_icon="💬")
st.title("Simple Q&A")
st.caption("Save question-and-answer pairs in PostgreSQL and read them through a Redis cache.")

st.subheader("Add a Q&A pair")
with st.form("create_qa"):
    question = st.text_input("Question")
    answer = st.text_area("Answer")
    submitted = st.form_submit_button("Save pair")

if submitted:
    try:
        result = requests.post(
            f"{API_URL}/qa",
            json={"question": question, "answer": answer},
            timeout=5,
        )
        if result.status_code == 201:
            saved_item = result.json()
            st.session_state["last_qa_id"] = saved_item["id"]
            st.success(f"Saved as Q&A ID {saved_item['id']}.")
        else:
            st.error(f"Could not save the pair: {result.text}")
    except requests.RequestException as error:
        st.error(f"Could not reach the API: {error}")

st.subheader("Look up a Q&A pair")
with st.form("read_qa"):
    item_id = st.number_input(
        "Q&A ID",
        min_value=1,
        step=1,
        value=int(st.session_state.get("last_qa_id", 1)),
    )
    lookup = st.form_submit_button("Load pair")

if lookup:
    try:
        result = requests.get(f"{API_URL}/qa/{int(item_id)}", timeout=5)
        if result.status_code == 200:
            found_item = result.json()
            st.markdown(f"**Question:** {found_item['question']}")
            st.markdown(f"**Answer:** {found_item['answer']}")
            st.caption(f"Cache status: {result.headers.get('X-Cache', 'unknown')}")
        elif result.status_code == 404:
            st.warning("No Q&A pair exists with that ID yet.")
        else:
            st.error(f"The API returned an error: {result.text}")
    except requests.RequestException as error:
        st.error(f"Could not reach the API: {error}")
