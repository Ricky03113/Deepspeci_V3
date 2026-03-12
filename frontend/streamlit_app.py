import sys
import os
# Ensure project root is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import streamlit as st
import requests
import json
from tools.document_processing import process_document

st.set_page_config(page_title="DeepSpeci Prototype", layout="wide")

st.title("🔍 DeepSpeci: AI Requirement Intelligence")
st.markdown("Convert enterprise artifacts into structured, validated user stories.")

tab1, tab2, tab3 = st.tabs(["📝 Paste Text", "📄 Upload Document", "🔗 Jira / Confluence"])

input_text = ""

with tab1:
    content = st.text_area("Paste requirement artifact here:", height=200)
    if content:
        input_text = content

with tab2:
    uploaded_file = st.file_uploader("Upload a document (PDF, TXT, DOCX, PNG, JPG)", type=['pdf', 'txt', 'docx', 'png', 'jpg', 'jpeg'])
    if uploaded_file is not None:
        # Save temp file for OCR
        temp_path = f"temp_{uploaded_file.name}"
        with open(temp_path, "wb") as f:
            f.write(uploaded_file.getvalue())

        with st.spinner("Extracting text and running OCR..."):
            extracted = process_document(temp_path)
            input_text = extracted
            st.success("Extracted text successfully.")
            st.text_area("Preview (First 1000 chars)", input_text[:1000] + "...", height=100)

        if os.path.exists(temp_path):
            os.remove(temp_path)

with tab3:
    st.info("🔌 Atlassian Rovo MCP Integration — requires MCP server running (see MCP_SERVER_URL in .env).")
    issue_key = st.text_input("Enter Jira Issue Key (e.g. PROJ-123)")
    if st.button("Fetch from Jira"):
        try:
            from tools.jira_mcp_tools import jira_get_issue
            issue_data = jira_get_issue.invoke({"issue_key": issue_key})
            input_text = str(issue_data)
            st.success("Fetched from Jira via MCP successfully.")
            st.text_area("Preview", input_text[:500] + "...", height=100)
        except Exception as e:
            st.error(f"Error fetching from Jira: {e}")

st.divider()

if st.button("🚀 Run DeepSpeci Analysis", type="primary"):
    if not input_text:
        st.error("Please provide input text via one of the methods above.")
    else:
        with st.spinner("Processing through LangGraph pipelines and AI agents... this may take a minute."):
            try:
                # Backend POST call
                response = requests.post("http://localhost:8000/process", json={"text": input_text}, timeout=300)
                if response.status_code == 200:
                    result = response.json()
                    st.success("✅ Processing Complete!")

                    col1, col2 = st.columns(2)
                    with col1:
                        st.subheader("📋 Document Metadata")
                        st.write(f"**Document Type:** {result.get('document_type')}")
                        st.write(f"**Domain:** {result.get('domain')}")
                        st.write(f"**Validation Passed:** {'✅' if result.get('validation_passed') else '❌'}")
                        st.write(f"**Quality Score:** {result.get('validation_score', 'N/A')}")

                    with col2:
                        st.subheader("📊 Validation Reports")

                        # Critique feedback
                        critique = result.get("critique_feedback", "")
                        if critique:
                            st.write(f"**Critique Feedback:** {critique}")

                        ambiguity = result.get("ambiguity_report", [])
                        if ambiguity:
                            st.write("**Ambiguity Detected:**")
                            for a in ambiguity:
                                st.write(f"- {a}")
                        else:
                            st.write("No major ambiguities.")

                        conflicts = result.get("conflict_report", [])
                        if conflicts:
                            st.write("**Conflicts Detected:**")
                            for c in conflicts:
                                st.write(f"- {c}")
                        else:
                            st.write("No logical conflicts.")

                    st.divider()
                    st.subheader("📝 Generated User Stories")
                    stories = result.get("user_stories", [])
                    if isinstance(stories, list):
                        for idx, story in enumerate(stories):
                            if isinstance(story, dict):
                                with st.expander(f"{story.get('story_id', f'US-{idx+1}')}: {story.get('title', 'User Story')}"):
                                    st.write(f"**Description:** {story.get('description', '')}")
                                    st.write("**Acceptance Criteria:**")
                                    acs = story.get('acceptance_criteria', [])
                                    if isinstance(acs, list):
                                        for ac in acs:
                                            st.write(f"- {ac}")
                                    else:
                                        st.write(acs)
                            else:
                                st.write(story)
                    else:
                        st.write(stories)

                    st.divider()
                    st.download_button("📥 Export as JSON", data=json.dumps(result, indent=2), file_name="deepspeci_output.json", mime="application/json")

                else:
                    st.error(f"Error from API: {response.text}")
            except requests.exceptions.ConnectionError:
                st.error("Could not connect to the Backend API. Make sure FastAPI is running on port 8000.")
            except Exception as e:
                st.error(f"Error during analysis: {e}")
