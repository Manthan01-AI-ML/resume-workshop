from dataclasses import dataclass

from job_requirements import skill_expression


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
        "Audit one public page and draft a revised title, description, and keyword plan.", "192,000+",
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
    ("salesforce", "salesforce crm", "salesforce lead management"): Course(
        "Lead Management in Salesforce", "Salesforce and Pathstream", "lead-management-in-salesforce",
        "Covers importing contacts, managing leads, and qualifying prospects in Salesforce.",
        "In a practice org, add five sample leads and document how you qualified them.", "37,000+",
    ),
    ("hubspot", "hubspot crm", "hubspot lead management"): Course(
        "Manage Leads with HubSpot", "Coursera", "manage-leads-hubspot",
        "Covers lead data, lifecycle stages, and preparing a marketing-to-sales handoff.",
        "Prepare a sample lead list with sources and lifecycle stages for a HubSpot import.",
    ),
    ("sales prospecting", "b2b prospecting", "lead generation"): Course(
        "Mastering Digital Prospecting Foundations", "LearnQuest", "mastering-digital-prospecting-foundations",
        "Covers buyer targeting and personalized outreach across digital channels.",
        "Pick three sample accounts, explain why they fit, and draft an outreach sequence.",
    ),
    ("sales pipeline management", "pipeline management", "salesforce opportunity management"): Course(
        "Opportunity Management in Salesforce", "Salesforce and Pathstream", "opportunity-management-in-salesforce",
        "Covers opportunity stages, quotes, and moving deals through a sales pipeline.",
        "Build a sample pipeline and explain what would move each deal to the next stage.", "19,000+",
    ),
    ("negotiation", "sales negotiation", "contract negotiation"): Course(
        "Successful Negotiation: Essential Strategies and Skills", "University of Michigan", "negotiation-skills",
        "Covers negotiation preparation, strategies, and practice exercises.",
        "Role-play a renewal and write down your alternatives, concessions, and agreed terms.", "1,660,000+",
    ),
    ("account management", "sales account management"): Course(
        "Account Management & Sales Force Design", "West Virginia University", "account-management",
        "Covers buying teams, account planning, and how sales teams support customer accounts.",
        "Create a one-page plan for a sample account with stakeholders and next steps.", "31,000+",
    ),
    ("power bi", "microsoft power bi"): Course(
        "Visualization for Data Analysis with Power BI", "Microsoft", "visualization-for-data-analysis-with-power-bi",
        "Covers data analysis and visualizations in Power BI.",
        "Build a dashboard from a public dataset and explain one trend it reveals.", "10,000+",
    ),
    ("medical terminology",): Course(
        "Medical Terminology I", "Rice University", "medical-terminology-1",
        "Covers medical word roots, prefixes, suffixes, and common terms.",
        "Make a glossary from a fictional clinic intake form and explain each term in plain language.", "71,000+",
    ),
    ("supply chain logistics", "logistics management"): Course(
        "Supply Chain Logistics", "Rutgers University", "supply-chain-logistics",
        "Covers transportation, warehousing, and inventory in logistics networks.",
        "Map the delivery and storage steps for a fictional product, with one cost and service trade-off.", "389,000+",
    ),
    ("customer service", "customer support", "customer care"): Course(
        "Customer Service Fundamentals", "Knowledge Accelerators", "customer-service-fundamentals",
        "Practice listening, diagnosing customer problems, and setting expectations.",
        "Write a response to a delayed-order complaint, plus the notes you would hand off to a teammate.", "64,000+",
    ),
    ("recruiting", "employee recruitment", "talent acquisition", "employee onboarding"): Course(
        "Recruiting, Hiring, and Onboarding Employees", "University of Minnesota", "recruiting-hiring-onboarding-employees",
        "Covers sourcing, candidate selection, and onboarding.",
        "Draft an interview scorecard and a first-week onboarding plan for a fictional role.", "188,000+",
    ),
    ("ux research", "user experience research", "usability testing"): Course(
        "Conduct UX Research and Test Early Concepts", "Google", "conduct-ux-research",
        "Covers planning usability studies and turning observations into design changes.",
        "Test a simple prototype and summarize one usability issue and the change you would make.", "350,000+",
    ),
    ("online teaching", "online instruction", "online lesson design"): Course(
        "Teaching Online: Design Engaging Digital Lessons", "UNSW Sydney", "teach-online",
        "Covers the design of digital lessons, activities, and assessments.",
        "Draft a short online lesson with one activity and a way to check understanding.", "202,000+",
    ),
    ("technical support", "it support", "it troubleshooting"): Course(
        "Technical Support Fundamentals", "Google", "technical-support-fundamentals",
        "Covers operating systems, networking basics, and troubleshooting.",
        "Write a troubleshooting checklist for a fictional laptop that cannot connect to Wi-Fi.", "2,440,000+",
    ),
    ("cybersecurity fundamentals", "cybersecurity basics", "cybersecurity"): Course(
        "Foundations of Cybersecurity", "Google", "foundations-of-cybersecurity",
        "Covers common security risks, defensive controls, and security ethics.",
        "Make a risk-and-control worksheet for a fictional team that handles customer data.", "1,960,000+",
    ),
    ("tableau", "tableau visualization", "tableau data visualization"): Course(
        "Fundamentals of Visualization with Tableau", "UC Davis", "data-visualization-tableau",
        "Covers chart selection and visual analysis in Tableau.",
        "Build a Tableau view from public data and annotate the main finding.", "280,000+",
    ),
    ("bookkeeping", "bookkeeping fundamentals"): Course(
        "Bookkeeping basics", "Intuit", "bookkeeping-basics",
        "Covers the accounting cycle and recording transactions.",
        "Post a week of fictional transactions to a ledger and produce a trial balance.", "404,000+",
    ),
}
COURSES_BY_SKILL = {skill: course for aliases, course in COURSE_CATALOGUE.items() for skill in aliases}


def suggest_courses(rows):
    suggestions = {}
    for row in rows:
        if row["status"] not in {"Evidence missing", "Partial"} or row.get("preferred"):
            continue
        options = row.get("alternatives") or [row["requirement"]]
        key = " ".join(options[0].casefold().strip(" .").split())
        if len(options) > 1:
            group = skill_expression(" or ".join(options))
            if isinstance(group, str) or group[0] != "or":
                continue
            if any(not isinstance(option, str) or option not in COURSES_BY_SKILL for option in group[1]):
                continue
            key = group[1][0]
        course = COURSES_BY_SKILL.get(key)
        if course:
            suggestions.setdefault(course.slug, (row["requirement"], course))
    return list(suggestions.values())[:4]
