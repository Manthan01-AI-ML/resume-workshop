from dataclasses import dataclass


@dataclass(frozen=True)
class Course:
    title: str
    provider: str
    slug: str
    covers: str
    practice: str
    enrollment: str = ""

    @property
    def url(self):
        return f"https://www.coursera.org/learn/{self.slug}"


# Match known skills exactly so a beginner course cannot stand in for years of
# experience or a named qualification.
COURSE_CATALOGUE = {
    ("kubernetes", "k8s", "kubernetes deployment", "deploy and roll back a service on kubernetes"): Course(
        "Fundamentals of Kubernetes Deployment", "LearnQuest", "kubernetes-deployment",
        "Covers cluster setup, deployments, scaling, and rollbacks.",
        "Deploy a small API, roll back a broken update, and save the manifests and steps.", "20,000+",
    ),
    ("docker",): Course(
        "Introduction to Containers w/ Docker, Kubernetes & OpenShift", "IBM",
        "ibm-containers-docker-kubernetes-openshift", "Covers Dockerfiles, container images, and registries.",
        "Write a Dockerfile for a small service and document how to build and run the image.", "169,000+",
    ),
    ("python", "python programming"): Course(
        "Programming for Everybody (Getting Started with Python)", "University of Michigan", "python",
        "Covers variables, loops, functions, and core Python syntax.",
        "Write a script that totals weekly sales from a sample file and handles missing values.", "3,600,000+",
    ),
    ("sql", "structured query language"): Course(
        "SQL for Data Science", "UC Davis", "sql-for-data-science",
        "Covers filtering, aggregation, subqueries, and joins.",
        "Join sample order and customer tables, then report monthly repeat purchases.", "730,000+",
    ),
    ("excel", "microsoft excel", "ms excel"): Course(
        "Excel Skills for Business: Essentials", "Macquarie University", "excel-essentials",
        "Covers spreadsheet formulas, formatting, and basic charts.",
        "Build a weekly expense tracker with totals and a spending chart.", "1,180,000+",
    ),
    ("ga4", "google analytics", "google analytics 4", "google analytics (ga4)"): Course(
        "Introduction to Google Analytics (GA4)", "Edureka", "introduction-google-analytics-ga4",
        "Covers event tracking, conversions, traffic sources, and reporting.",
        "Use a demo property to compare two channels and write one recommendation.",
    ),
    ("seo", "search engine optimization", "search engine optimisation"): Course(
        "Google SEO Fundamentals", "UC Davis", "seo-fundamentals",
        "Covers keyword research and on-page, off-page, and technical SEO.",
        "Audit one public page and draft a revised title, description, and keyword plan.",
    ),
    ("google ads", "marketing analytics"): Course(
        "Assess for Success: Marketing Analytics and Measurement", "Google", "assess-for-success",
        "Covers campaign measurement with Google Ads, KPIs, return on ad spend, and A/B tests.",
        "Use sample campaign data to calculate return on ad spend and propose a budget change.", "280,000+",
    ),
    ("project management", "project planning"): Course(
        "Foundations of Project Management", "Google", "project-management-foundations",
        "Covers the project life cycle, roles, and project management approaches.",
        "Define a small project's milestones and map who owns each phase.", "3,300,000+",
    ),
    ("financial accounting", "financial statements", "financial reporting"): Course(
        "Accounting: Principles of Financial Accounting", "IESE Business School", "financial-accounting",
        "Covers accrual accounting, balance sheets, income statements, and cash flows.",
        "Record sample transactions and reconcile a simple balance sheet.", "179,000+",
    ),
    ("figma", "figma prototyping"): Course(
        "Create High-Fidelity Designs and Prototypes in Figma", "Google", "high-fidelity-designs-prototype",
        "Covers high-fidelity mockups, design systems, and interactive prototypes.",
        "Prototype three screens in Figma and document one usability improvement.", "340,000+",
    ),
}
COURSES_BY_SKILL = {skill: course for aliases, course in COURSE_CATALOGUE.items() for skill in aliases}


def suggest_courses(rows):
    suggestions = {}
    for row in rows:
        if row["status"] != "Evidence missing" or row.get("preferred"):
            continue
        options = row.get("alternatives") or [row["requirement"]]
        if len(options) != 1:
            continue
        key = " ".join(options[0].casefold().strip(" .").split())
        course = COURSES_BY_SKILL.get(key)
        if course:
            suggestions.setdefault(course.slug, (row["requirement"], course))
    return list(suggestions.values())[:4]
