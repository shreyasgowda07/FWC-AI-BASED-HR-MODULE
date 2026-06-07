"""Seed data and demo users for FWC TalentFlow AI."""

from urllib.parse import quote


def _avatar(name: str) -> str:
    return f"https://ui-avatars.com/api/?name={quote(name)}&background=6366f1&color=fff&size=128&bold=true"


DEFAULT_JD = {
    "title": "Full Stack Software Engineer",
    "skills": ["React.js", "Node.js", "TypeScript", "CSS3", "System Design"],
    "experience": 4,
    "text": (
        "We are seeking a senior Full Stack Developer skilled in React.js, Node.js, and TypeScript. "
        "Experience designing responsive layouts, high performance styling systems, and solid database "
        "query optimization is key. Expected experience is 4+ years."
    ),
}

DEFAULT_CANDIDATES = [
    {
        "id": "cand-1",
        "name": "Emily Watson",
        "email": "emily.watson@gmail.com",
        "experience": 6,
        "skills": "React.js, TypeScript, Node.js, CSS3, GraphQL, System Design",
        "education": "B.S. in Computer Science",
        "resumeText": (
            "Frontend heavy full-stack developer with 6 years of experience. Expert in React.js, "
            "TypeScript, CSS custom properties, and Node.js microservices."
        ),
        "score": 95,
        "matchedSkills": ["React.js", "Node.js", "TypeScript", "CSS3", "System Design"],
        "status": "Shortlisted",
        "interviewData": {
            "transcript": (
                "I have extensive experience building scalable React portals and high-performance layout systems."
            ),
            "sentiment": "Very Professional",
            "confidence": 96,
            "speechRate": 132,
            "recordings": [],
            "recordingUrl": None,
            "durationSec": 0,
        },
    },
    {
        "id": "cand-2",
        "name": "James Cooper",
        "email": "jcooper@yahoo.com",
        "experience": 4,
        "skills": "React.js, Node.js, JavaScript, Postgres, Git, Docker",
        "education": "B.A. in Software Engineering",
        "resumeText": "Full stack developer. 4 years of experience working with React and Node.js.",
        "score": 74,
        "matchedSkills": ["React.js", "Node.js"],
        "status": "Interviewed",
        "interviewData": {
            "transcript": "I work with React and Node.js daily.",
            "sentiment": "Confident & Tech-focused",
            "confidence": 88,
            "speechRate": 120,
            "recordings": [],
            "recordingUrl": None,
            "durationSec": 0,
        },
    },
    {
        "id": "cand-3",
        "name": "Lily Thorne",
        "email": "lily.thorne@gmail.com",
        "experience": 2,
        "skills": "React.js, JavaScript, HTML5, CSS3, Figma",
        "education": "Bootcamp Graduate",
        "resumeText": "UI/UX Developer with 2 years of React.js frontend development.",
        "score": 55,
        "matchedSkills": ["React.js", "CSS3"],
        "status": "Screened",
        "interviewData": None,
    },
    {
        "id": "cand-alex-123",
        "name": "Alex Rivera",
        "email": "alex.rivera@gmail.com",
        "experience": 4,
        "skills": "React.js, Node.js, JavaScript, TypeScript, CSS3, Redux, PostgreSQL",
        "education": "B.S. in Computer Science",
        "resumeText": "Frontend Engineer with 4 years of experience building modern web apps with React.js.",
        "score": 84,
        "matchedSkills": ["React.js", "Node.js", "TypeScript", "CSS3"],
        "status": "Screened",
        "interviewData": None,
    },
]

DEMO_USERS = [
    {
        "role": "recruiter",
        "name": "Sarah Jenkins",
        "title": "Talent Acquisition Lead",
        "email": "sarah.jenkins@fwc-solutions.com",
        "password": "recruiter123",
        "avatar": _avatar("Sarah Jenkins"),
    },
    {
        "role": "recruiter",
        "name": "Marcus Lee",
        "title": "Senior Technical Recruiter",
        "email": "marcus.lee@fwc-solutions.com",
        "password": "recruiter123",
        "avatar": _avatar("Marcus Lee"),
    },
    {
        "role": "candidate",
        "name": "Alex Rivera",
        "title": "Full Stack Engineer Applicant",
        "email": "alex.rivera@gmail.com",
        "password": "candidate123",
        "avatar": _avatar("Alex Rivera"),
    },
    {
        "role": "candidate",
        "name": "Emily Watson",
        "title": "Senior Full Stack Applicant",
        "email": "emily.watson@gmail.com",
        "password": "candidate123",
        "avatar": _avatar("Emily Watson"),
    },
    {
        "role": "admin",
        "name": "System Admin",
        "title": "HR Operations Manager",
        "email": "admin.ops@fwc-solutions.com",
        "password": "admin123",
        "avatar": _avatar("System Admin"),
    },
]

INTERVIEW_QUESTIONS = [
    "Tell us about a time you solved a complex bug in a React or Javascript application. What was your process?",
    "Explain your experience with modern styling systems. How do you design high-performance responsive interfaces?",
]
