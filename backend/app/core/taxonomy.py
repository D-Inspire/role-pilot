"""Technology/skill taxonomy shared by expertise discovery, topic research and job matching.

Each skill has aliases (matched as whole words), a category (used for content pillars) and
a family (used to detect *adjacent* skills — related but not proven expertise).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    family: str
    aliases: tuple[str, ...] = field(default_factory=tuple)
    match_name: bool = True  # False when the bare name is a common English word ("Go", "Excel")


_SKILLS: list[Skill] = [
    # Frontend
    Skill("React", "Frontend Engineering", "frontend", ("react", "reactjs", "react.js", "jsx", "react hooks")),
    Skill("Next.js", "Frontend Engineering", "frontend", ("next.js", "nextjs", "next js", "app router")),
    Skill("TypeScript", "Frontend Engineering", "javascript", ("typescript", "ts", "tsx")),
    Skill("JavaScript", "Frontend Engineering", "javascript", ("javascript", "js", "ecmascript", "es6")),
    Skill("Vue", "Frontend Engineering", "frontend", ("vue", "vue.js", "vuejs", "nuxt")),
    Skill("Angular", "Frontend Engineering", "frontend", ("angular",)),
    Skill("Tailwind CSS", "Frontend Engineering", "frontend", ("tailwind", "tailwindcss")),
    Skill("CSS", "Frontend Engineering", "frontend", ("css", "scss", "sass", "flexbox")),
    Skill("Accessibility", "Frontend Engineering", "frontend", ("accessibility", "a11y", "wcag", "aria")),
    # Backend
    Skill("Python", "Backend & APIs", "python", ("python", "python3", "pip", "pydantic")),
    Skill("FastAPI", "Backend & APIs", "python", ("fastapi",)),
    Skill("Django", "Backend & APIs", "python", ("django",)),
    Skill("Flask", "Backend & APIs", "python", ("flask",)),
    Skill("Node.js", "Backend & APIs", "javascript", ("node", "nodejs", "express", "express.js", "nestjs")),
    Skill("Go", "Backend & APIs", "systems", ("golang", "go lang"), match_name=False),
    Skill("Java", "Backend & APIs", "jvm", ("java", "spring boot")),
    Skill("REST APIs", "Backend & APIs", "api", ("rest api", "restful", "rest apis", "openapi", "api design")),
    Skill("GraphQL", "Backend & APIs", "api", ("graphql",)),
    Skill("PostgreSQL", "Data Engineering", "databases", ("postgres", "postgresql", "psql", "pgvector")),
    Skill("SQL", "Data Engineering", "databases", ("sql", "mysql", "sqlite", "query optimization")),
    Skill("MongoDB", "Data Engineering", "databases", ("mongodb", "mongo")),
    Skill("Redis", "Backend & APIs", "databases", ("redis",)),
    # Data
    Skill("Data Analysis", "Data & Analytics", "data", ("data analysis", "data analyst", "analytics", "eda")),
    Skill("pandas", "Data & Analytics", "data", ("pandas", "dataframe", "numpy")),
    Skill("Power BI", "Data & Analytics", "data", ("power bi", "powerbi", "dax")),
    Skill("Excel", "Data & Analytics", "data", ("microsoft excel", "excel formulas", "vlookup", "pivot table"),
          match_name=False),
    Skill("Data Visualization", "Data & Analytics", "data", ("data visualization", "matplotlib", "tableau")),
    # AI
    Skill("Machine Learning", "AI & Automation", "ai", ("machine learning", "ml", "scikit-learn", "sklearn")),
    Skill("LLM Applications", "AI & Automation", "ai",
          ("llm", "llms", "large language model", "gpt", "openai api", "claude api", "prompt engineering",
           "rag", "retrieval augmented", "embeddings", "langchain", "langgraph", "ai agent", "ai agents")),
    Skill("Automation", "AI & Automation", "ai", ("automation", "workflow automation", "zapier", "n8n", "celery")),
    Skill("Deep Learning", "AI & Automation", "ai", ("deep learning", "pytorch", "tensorflow", "neural network")),
    # DevOps / Cloud
    Skill("Docker", "DevOps & Cloud", "devops", ("docker", "dockerfile", "docker compose", "containers")),
    Skill("Kubernetes", "DevOps & Cloud", "devops", ("kubernetes", "k8s", "helm")),
    Skill("AWS", "DevOps & Cloud", "cloud", ("aws", "amazon web services", "lambda", "s3", "ec2")),
    Skill("Azure", "DevOps & Cloud", "cloud", ("azure",)),
    Skill("GCP", "DevOps & Cloud", "cloud", ("gcp", "google cloud")),
    Skill("CI/CD", "DevOps & Cloud", "devops", ("ci/cd", "github actions", "gitlab ci", "jenkins", "pipelines")),
    Skill("Linux", "DevOps & Cloud", "devops", ("linux", "bash", "shell scripting", "ubuntu")),
    Skill("Git", "DevOps & Cloud", "devops", ("git", "github", "version control")),
    # Security
    Skill("Cybersecurity", "Cybersecurity", "security", ("cybersecurity", "infosec", "security engineering")),
    Skill("Penetration Testing", "Cybersecurity", "security",
          ("penetration testing", "pentest", "pentesting", "burp suite", "metasploit", "ctf")),
    Skill("Application Security", "Cybersecurity", "security",
          ("owasp", "xss", "sql injection", "csrf", "appsec", "secure coding", "prompt injection")),
    Skill("Network Security", "Cybersecurity", "security", ("network security", "firewall", "wireshark", "nmap")),
    # QA
    Skill("Testing / QA", "Quality Engineering", "qa",
          ("testing", "qa", "quality assurance", "pytest", "jest", "unit tests", "test automation")),
    Skill("Playwright", "Quality Engineering", "qa", ("playwright", "cypress", "selenium", "e2e tests")),
    # Mobile
    Skill("Flutter", "Mobile Development", "mobile", ("flutter", "dart")),
    Skill("React Native", "Mobile Development", "mobile", ("react native", "expo")),
    # Support
    Skill("Technical Support", "Technical Support", "support", ("technical support", "helpdesk", "troubleshooting")),
]

ROLE_FAMILIES: dict[str, tuple[str, ...]] = {
    "frontend": ("frontend", "front-end", "front end", "react", "next.js", "ui engineer", "web developer"),
    "backend": ("backend", "back-end", "back end", "api engineer", "server"),
    "full_stack": ("full stack", "full-stack", "fullstack"),
    "python": ("python",),
    "javascript": ("javascript", "typescript", "node"),
    "ai": ("ai engineer", "machine learning", "ml engineer", "llm", "automation", "ai application"),
    "data": ("data analyst", "data engineer", "analytics", "business intelligence", "data scientist"),
    "qa": ("qa", "quality", "test engineer", "sdet", "tester"),
    "devops": ("devops", "sre", "site reliability", "platform engineer", "cloud engineer", "infrastructure"),
    "security": ("security", "cyber", "penetration", "appsec", "soc analyst"),
    "support": ("support engineer", "technical support", "customer support engineer"),
    "mobile": ("mobile", "flutter", "ios", "android", "react native"),
    "software": ("software engineer", "software developer", "developer", "programmer", "engineer"),
}

ADJACENT_FAMILIES: dict[str, set[str]] = {
    "frontend": {"javascript", "mobile"},
    "javascript": {"frontend", "api"},
    "python": {"api", "data", "ai"},
    "api": {"python", "javascript", "databases"},
    "databases": {"data", "api"},
    "data": {"python", "databases", "ai"},
    "ai": {"python", "data"},
    "devops": {"cloud"},
    "cloud": {"devops"},
    "security": {"devops"},
    "qa": {"frontend", "python"},
    "mobile": {"frontend"},
}


def all_skills() -> list[Skill]:
    return list(_SKILLS)


@lru_cache
def _alias_patterns() -> list[tuple[re.Pattern[str], Skill]]:
    pats: list[tuple[re.Pattern[str], Skill]] = []
    for skill in _SKILLS:
        names = {*skill.aliases} | ({skill.name.lower()} if skill.match_name else set())
        for alias in sorted(names, key=len, reverse=True):
            # Two-letter aliases like "ts"/"ml"/"qa"/"js" are only trusted as standalone tokens.
            pats.append((re.compile(r"(?<![a-z0-9.@/])" + re.escape(alias) + r"(?![a-z0-9])", re.IGNORECASE), skill))
    return pats


def find_skills(text: str) -> dict[str, int]:
    """Return {skill_name: mention_count} for skills mentioned in text."""
    counts: dict[str, int] = {}
    lowered = (text or "").lower()
    for pattern, skill in _alias_patterns():
        n = len(pattern.findall(lowered))
        if n:
            counts[skill.name] = max(counts.get(skill.name, 0), n)
    return counts


@lru_cache
def skill_by_name(name: str) -> Skill | None:
    for s in _SKILLS:
        if s.name.lower() == name.lower():
            return s
    return None


def is_adjacent(skill_a: str, skill_b: str) -> bool:
    a, b = skill_by_name(skill_a), skill_by_name(skill_b)
    if not a or not b or a.name == b.name:
        return False
    return a.family == b.family or b.family in ADJACENT_FAMILIES.get(a.family, set())


def role_families_for_title(title: str) -> list[str]:
    t = (title or "").lower()
    return [fam for fam, kws in ROLE_FAMILIES.items() if any(kw in t for kw in kws)]


def families_for_skills(skills: list[str]) -> set[str]:
    fams: set[str] = set()
    for name in skills:
        s = skill_by_name(name)
        if s:
            fams.add(s.family)
            if s.family in ("javascript",):
                fams.add("frontend")
            if s.family in ("databases", "api"):
                fams.add("backend")
    return fams
