import streamlit as st
from matcher import match_grants, explain_match, generate_draft

st.set_page_config(
    page_title="Grant Matcher — Mary's House",
    page_icon="🏠",
    layout="wide"
)

st.title("🏠 Grant Matcher — Mary's House")
st.caption("Find and rank funding opportunities across corporate, legal, financial and community sectors")

with st.sidebar:
    st.header("Organisation profile")
    org_name = st.text_input("Organisation name", value="Mary's House")
    mission = st.text_area(
        "Mission statement",
        value="Providing crisis shelter, support services and pathways to safety for women and children escaping domestic violence in NSW.",
        height=120
    )
    programs = st.multiselect(
        "Programs",
        ["Crisis shelter", "Counselling", "Legal aid", "Housing support",
         "Children's programs", "Financial resilience", "Case management"],
        default=["Crisis shelter", "Counselling", "Housing support"]
    )
    location = st.selectbox("State", ["NSW", "VIC", "QLD", "WA", "SA"], index=0)
    st.divider()
    run = st.button("🔍 Find grants", type="primary", use_container_width=True)
    st.caption("Each session costs approx. $0.05 in OpenAI API fees.")

if run:
    if not mission or not programs:
        st.warning("Please enter a mission statement and select at least one program.")
        st.stop()

    org_profile = {
        "name": org_name,
        "mission": mission,
        "programs": programs,
        "location": location
    }

    with st.spinner("Scoring grants with AI — this takes about 20 seconds..."):
        results = match_grants(org_profile)

    warm = [r for r in results if r["warm_lead"]]
    high = [r for r in results if r.get("priority") == "high"]

    col1, col2, col3 = st.columns(3)
    col1.metric("Total matches found", len(results))
    col2.metric("🤝 Warm leads", len(warm))
    col3.metric("🏆 High priority", len(high))

    st.divider()

    tab1, tab2, tab3 = st.tabs(["⭐ All results", "🤝 Warm leads only", "🏆 High priority only"])

    def render_results(grants_list, org_profile):
        if not grants_list:
            st.info("No results in this category.")
            return
        for grant in grants_list:
            warm_badge = "🤝 " if grant["warm_lead"] else ""
            label = f"{warm_badge}**{grant['name']}** · {grant['sector_label']} · Match: {grant['total_score']}%"
            with st.expander(label):
                c1, c2, c3 = st.columns(3)
                c1.metric("Match score", f"{grant['total_score']}%")
                c2.metric("AI relevance", f"{grant['relevance_score']}%")
                c3.metric("Priority", grant.get("priority", "—").capitalize())

                if grant["warm_lead"]:
                    st.success(f"✅ Existing relationship via **{grant['existing_partner']}** — apply here first")

                if grant.get("url"):
                    st.markdown(f"🔗 [Visit funder website]({grant['url']})")

                st.markdown("**Why it matches:**")
                with st.spinner("Generating explanation..."):
                    explanation = explain_match(grant, org_profile)
                st.info(explanation)

                if grant.get("alignment_notes"):
                    st.caption(f"💡 Tip: {grant['alignment_notes']}")

                if st.button("📝 Generate draft application opening", key=f"draft_{grant['name']}"):
                    with st.spinner("Writing draft..."):
                        draft = generate_draft(grant, org_profile)
                    st.markdown("**Draft application opening:**")
                    st.text_area("Copy and edit this:", value=draft, height=220, key=f"text_{grant['name']}")

    with tab1:
        render_results(results, org_profile)
    with tab2:
        render_results(warm, org_profile)
    with tab3:
        render_results(high, org_profile)

else:
    st.info("👈 Fill in Mary's House's profile in the sidebar and click **Find grants** to begin.")
    st.markdown("""
    **This tool will:**
    - Score all grant sources by relevance to your mission
    - Pin warm leads (Holding Redlich, Ord Minnett, Rotary) to the top
    - Explain why each grant is a match
    - Generate a draft application opening on request
    """)
