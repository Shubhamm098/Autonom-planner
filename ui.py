"""
Streamlit UI for the Autonomous AI Agent
==========================================
A clean, functional frontend that calls the FastAPI backend.

Run with:
    streamlit run ui.py

Make sure the FastAPI server is already running on port 8000:
    $env:PYTHONUTF8=1; python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
"""
import streamlit as st
import httpx
import json
import time
import os

# ── Page config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Autonomous AI Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Reads from env var on Render, falls back to localhost for local dev
API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000")

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🤖 AI Agent")
    st.caption("Autonomous Document Generator")
    st.divider()

    st.subheader("⚙️ Settings")
    session_id = st.text_input(
        "Session ID (optional)",
        placeholder="Leave blank to auto-generate",
        help="Use the same session ID across requests to maintain conversation memory.",
    )



# ── Main content ─────────────────────────────────────────────────────────────
st.title("🤖 Autonomous AI Agent")
st.caption("Enter any business request — the agent plans, executes, and generates a Word document.")

st.divider()

request_text = st.text_area(
    "💬 Your Request",
    height=120,
    placeholder=(
        "e.g. Create a project plan for launching a mobile app in Q3 2025...\n"
        "or simply: We need to expand. Help."
    ),
)

col1, col2 = st.columns([1, 4])
with col1:
    run_btn = st.button("🚀 Run Agent", type="primary", use_container_width=True)
with col2:
    st.caption("The agent will autonomously plan tasks, execute each step, self-check quality, and produce a .docx document.")


# ── Agent execution ──────────────────────────────────────────────────────────
if run_btn:
    if not request_text.strip():
        st.warning("Please enter a request first.")
        st.stop()

    payload = {"request": request_text.strip()}
    if session_id.strip():
        payload["session_id"] = session_id.strip()

    # Progress UI
    with st.status("🧠 Agent is working...", expanded=True) as status:
        st.write("📡 Sending request to agent...")

        try:
            start_time = time.time()
            response = httpx.post(
                f"{API_BASE}/agent",
                json=payload,
                timeout=180.0,
            )
            elapsed = time.time() - start_time

            if response.status_code == 422:
                status.update(label="❌ Request blocked by guardrails", state="error")
                err = response.json()
                st.error("**Guardrail triggered:**")
                for e in err.get("detail", []):
                    st.error(f"• {e.get('msg', e)}")
                st.stop()

            if response.status_code != 200:
                status.update(label=f"❌ Error {response.status_code}", state="error")
                st.error(response.text)
                st.stop()

            data = response.json()
            status.update(
                label=f"✅ Completed in {elapsed:.1f}s  |  {data['successful_tasks']}/{data['total_tasks']} tasks succeeded",
                state="complete",
                expanded=False,
            )

        except httpx.ConnectError:
            status.update(label="❌ Cannot connect to API", state="error")
            st.error(
                "Make sure the FastAPI server is running:\n\n"
                "```powershell\n$env:PYTHONUTF8=1; python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000\n```"
            )
            st.stop()
        except httpx.TimeoutException:
            status.update(label="❌ Request timed out (180s)", state="error")
            st.error("The agent took too long. Try a simpler request or check your Groq API key.")
            st.stop()

    # ── Results ───────────────────────────────────────────────────────────────
    plan = data.get("plan", {})
    reflection = data.get("reflection", {})
    exec_log = data.get("execution_log", [])
    doc_id = data.get("document_id", "")
    download_url = data.get("download_url", "")

    st.success(f"✅ **{plan.get('title', 'Document Generated')}**  |  `{data.get('execution_time_ms', 0)}ms`")

    # ── Top metrics ───────────────────────────────────────────────────────────
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Tasks Completed", f"{data['successful_tasks']}/{data['total_tasks']}")
    m2.metric("Completeness", f"{reflection.get('completeness_score', 0)}/10")
    m3.metric("Quality Score", f"{reflection.get('quality_score', 0)}/10")
    m4.metric("Status", "✅ Approved" if reflection.get("approved") else "⚠️ Review")

    st.divider()

    # ── Two columns: Plan + Execution ─────────────────────────────────────────
    left, right = st.columns(2)

    with left:
        st.subheader("📋 Agent's Execution Plan")
        st.caption(f"**Objective:** {plan.get('objective', '')}")

        assumptions = plan.get("assumptions", [])
        if assumptions:
            with st.expander(f"📌 Assumptions ({len(assumptions)})", expanded=True):
                for a in assumptions:
                    st.markdown(f"- {a}")

        for task in plan.get("tasks", []):
            priority = task.get("priority", "medium")
            emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(priority, "🟡")
            with st.expander(f"{emoji} Task {task['task_id']}: {task['title']}", expanded=False):
                st.caption(task.get("description", ""))
                for step in task.get("steps", []):
                    st.markdown(f"→ **[{step['tool']}]** {step['description']}")

    with right:
        st.subheader("⚙️ Execution Log")

        for task_result in exec_log:
            status_icon = {"success": "✅", "partial": "⚠️", "failed": "❌"}.get(
                task_result["status"], "❓"
            )
            with st.expander(
                f"{status_icon} {task_result['title']} — {task_result['summary']}",
                expanded=False,
            ):
                for step in task_result.get("steps", []):
                    step_icon = "✅" if step["status"] == "success" else "❌"
                    st.markdown(f"{step_icon} `{step['tool']}` — {step['status']}")
                    if step.get("error"):
                        st.error(step["error"])

    st.divider()

    # ── Reflection ─────────────────────────────────────────────────────────────
    st.subheader("🔍 Agent Self-Check (Reflection)")
    rc1, rc2 = st.columns(2)

    with rc1:
        score_c = reflection.get("completeness_score", 0)
        st.metric("Completeness", f"{score_c}/10")
        st.progress(score_c / 10)

    with rc2:
        score_q = reflection.get("quality_score", 0)
        st.metric("Quality", f"{score_q}/10")
        st.progress(score_q / 10)

    if reflection.get("issues_found"):
        with st.expander("⚠️ Issues Found"):
            for issue in reflection["issues_found"]:
                st.markdown(f"- {issue}")

    if reflection.get("improvements_made"):
        with st.expander("✅ Improvements Applied"):
            for imp in reflection["improvements_made"]:
                st.markdown(f"- {imp}")

    st.divider()

    # ── Download ───────────────────────────────────────────────────────────────
    st.subheader("📄 Download Word Document")

    try:
        doc_response = httpx.get(f"{API_BASE}/download/{doc_id}", timeout=30)
        if doc_response.status_code == 200:
            st.download_button(
                label="⬇️ Download .docx",
                data=doc_response.content,
                file_name=f"agent-{doc_id[:8]}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
                type="primary",
            )
        else:
            st.error("Could not fetch document from server.")
            st.code(f"{API_BASE}{download_url}")
    except Exception as e:
        st.warning(f"Auto-download failed. Use this URL manually:\n`{API_BASE}{download_url}`")

    # ── Raw JSON (collapsible) ─────────────────────────────────────────────────
    with st.expander("🔧 Full API Response (JSON)", expanded=False):
        st.json(data)

    # ── Session info ───────────────────────────────────────────────────────────
    st.caption(f"Session ID: `{data.get('session_id', 'N/A')}`  |  Doc ID: `{doc_id}`")


# ── Session History ───────────────────────────────────────────────────────────
st.divider()
if session_id.strip():
    st.subheader("🧠 Conversation Memory")
    if st.button("Load Session History"):
        try:
            r = httpx.get(f"{API_BASE}/history/{session_id.strip()}", timeout=10)
            if r.status_code == 200:
                hist = r.json()
                if hist["total_interactions"] == 0:
                    st.info("No history found for this session ID yet.")
                else:
                    st.success(f"{hist['total_interactions']} interaction(s) in this session")
                    for entry in hist["entries"]:
                        with st.expander(f"[{entry['timestamp'][:10]}] {entry['request'][:60]}..."):
                            st.markdown(f"**Summary:** {entry['summary']}")
                            st.caption(f"Doc ID: `{entry['document_id']}`")
        except Exception as e:
            st.error(f"Could not load history: {e}")
