"""Ask: a RAG chat over Pathfinder's data, personalised by a short profile quiz."""

import html

import streamlit as st

from core import agent
from core import queries as q
from core.theme import badge_html, badges, icon, note, page_header, section_title, source_badge_html

SUGGESTIONS = [
    "Should I take a job or do a master's in AI?",
    "Which cybersecurity master's has the earliest deadline?",
    "Which software engineering master's is cheapest?",
    "How much preparation does cybersecurity need compared with cloud and DevOps?",
]

st.session_state.setdefault("chat", [])        # [{"role", "content", "sources": [Source]}]
st.session_state.setdefault("profile", None)   # agent.Profile once the quiz is saved or skipped
st.session_state.setdefault("editing_profile", False)


@st.cache_resource(show_spinner="Preparing the search index…")
def _index(version: float):
    """The Chroma index, rebuilt only when the database changes."""
    return agent.get_index()


def profile_quiz() -> None:
    """Three questions. Every one is optional; 'Skip' saves an empty profile."""
    fields = q.fields()["name"].tolist()
    current = st.session_state.profile or agent.Profile()
    with st.form("profile_quiz", border=True):
        st.markdown("**A few questions first.** They help tailor answers to you. All optional.")
        interests = st.multiselect("Which fields interest you?", fields, default=current.interests,
                                   placeholder="Choose one or more")
        c1, c2 = st.columns([1, 2], gap="large")
        with c1:
            cgpa = st.number_input("Your CGPA (out of 10)", min_value=0.0, max_value=10.0, step=0.1,
                                   value=current.cgpa, placeholder="Optional", format="%.1f")
        with c2:
            goal = st.radio("What's your main goal?", agent.GOALS, horizontal=True,
                            index=agent.GOALS.index(current.goal) if current.goal in agent.GOALS else None)
        save, skip, _ = st.columns([1, 1, 4])
        if save.form_submit_button("Save profile", type="primary"):
            st.session_state.profile = agent.Profile(interests=interests, cgpa=cgpa, goal=goal)
            st.session_state.editing_profile = False
            st.rerun()
        if skip.form_submit_button("Skip"):
            st.session_state.profile = st.session_state.profile or agent.Profile()
            st.session_state.editing_profile = False
            st.rerun()


def profile_summary(p: agent.Profile) -> None:
    """One quiet row: what the advisor knows about you, and a way to change it."""
    parts = []
    if p.interests:
        parts += [badge_html(i) for i in p.interests]
    if p.cgpa is not None:
        parts.append(badge_html(f"CGPA {p.cgpa:.1f}"))
    if p.goal:
        parts.append(badge_html(p.goal, "solid"))
    left, right = st.columns([6, 1], vertical_alignment="center")
    with left:
        if parts:
            badges(*parts)
        else:
            note("No profile: answers won't be personalised.")
    with right:
        if st.button("Edit profile", key="edit_profile"):
            st.session_state.editing_profile = True
            st.rerun()


def sources_block(sources: list) -> None:
    if not sources:
        return
    rows = []
    for s in sources:  # numbered as cited in the answer, e.g. [3]
        title = html.escape(s.title)
        link = (f'<a href="{html.escape(s.url, quote=True)}" target="_blank" rel="noopener noreferrer">{title}</a>'
                if s.url else title)
        rows.append(f'<div class="pf-source"><span class="pf-source-num">[{s.number}]</span>{link}'
                    f'{source_badge_html(s.verified)}</div>')
    st.markdown(
        f'<div class="pf-sources"><div class="pf-sources-title">Sources</div>{"".join(rows)}</div>',
        unsafe_allow_html=True,
    )


def show_message(m: dict) -> None:
    avatar = ":material/person:" if m["role"] == "user" else ":material/explore:"
    with st.chat_message(m["role"], avatar=avatar):
        st.markdown(m["content"])
        if m["role"] == "assistant":
            sources_block(m.get("sources", []))


def answer(question: str) -> None:
    """Show the question, stream the answer, store both."""
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat]
    show_message({"role": "user", "content": question})
    st.session_state.chat.append({"role": "user", "content": question})
    with st.chat_message("assistant", avatar=":material/explore:"):
        try:
            stream = agent.ask(question, history, st.session_state.profile,
                               index=_index(q.db_version()))
            st.write_stream(stream)
        except agent.AgentError as e:
            st.session_state.chat.pop()  # let them ask again
            st.error(str(e), icon=":material/error:")
            return
        sources_block(stream.answer.sources)
    st.session_state.chat.append({"role": "assistant", "content": stream.answer.text,
                                  "sources": stream.answer.sources})


# -- Page ------------------------------------------------------------------
page_header(["Home", "Ask"], key="ask")
section_title(
    "Ask Pathfinder",
    eyebrow="Advisor",
    icon_name="message-circle",
    subtitle="Questions about fields, programmes and career paths. Answers come only from Pathfinder's data, with sources.",
)

if not agent.has_api_key():
    st.info(
        "The advisor is off: no Gemini API key is set. Running locally, copy `.env.example` to `.env`, "
        f"put your key after `{agent.API_KEY_ENV}=` and restart. On a hosted copy (e.g. Render), add "
        f"`{agent.API_KEY_ENV}` as an environment variable in the host's dashboard. The other pages work without it.",
        icon=":material/key:",
    )

if st.session_state.profile is None or st.session_state.editing_profile:
    profile_quiz()
else:
    profile_summary(st.session_state.profile)

for m in st.session_state.chat:
    show_message(m)

pending = st.session_state.pop("pending_question", None)
ready = st.session_state.profile is not None and not st.session_state.editing_profile

if ready and not st.session_state.chat and not pending:
    st.markdown(f'<div class="pf-sources-title" style="margin-top:2rem">{icon("sparkles", 13)} Try asking</div>',
                unsafe_allow_html=True)
    for i, s in enumerate(SUGGESTIONS):
        if st.button(s, key=f"suggest_{i}"):
            st.session_state.pending_question = s
            st.rerun()

typed = st.chat_input("Ask about a field, a programme or your next step…", disabled=not ready)
question = typed or pending
if question:
    answer(question)

if st.session_state.chat:
    if st.button("Clear conversation", key="clear_chat"):
        st.session_state.chat = []
        st.rerun()
    note("Answers draw only on Pathfinder's records. Figures marked Estimate are unverified; "
         "always confirm fees and deadlines on the university's own page.")
