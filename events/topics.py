TOPICS = [
    (
        "Software Engineering",
        [
            "software",
            "programacion",
            "programación",
            "javascript",
            "python",
            "react",
            "backend",
            "frontend",
            "web development",
            "java",
            "code",
            "coding",
            "hackathon",
            "devfest",
            "quarkus",
            "low-code",
            "no-code",
            "power apps",
        ],
    ),
    (
        "Artificial Intelligence",
        [
            "inteligencia artificial",
            "artificial intelligence",
            "generative ai",
            "gen ai",
            " ia ",
            " ai ",
            "claude",
            "gemini",
            "llm",
            "rag",
        ],
    ),
    (
        "Deep Learning",
        [
            "deep learning",
            "neural network",
            "redes neuronales",
            "pytorch",
            "tensorflow",
        ],
    ),
    (
        "Data Science",
        [
            "data science",
            "datos",
            "data engineering",
            "analytics",
            "analitica",
            "analítica",
            "databricks",
            "lakehouse",
            "sql",
            "fabric",
            "power bi",
        ],
    ),
    (
        "Cybersecurity",
        [
            "cybersecurity",
            "ciberseguridad",
            "seguridad informatica",
            "hacking",
            "ctf",
            "appsec",
            "owasp",
            "security",
        ],
    ),
    (
        "AI Governance",
        ["ai governance", "gobernanza", "responsible ai", "ai ethics", "etica de ia"],
    ),
    (
        "UX/UI",
        [
            "ux",
            "ui",
            "user experience",
            "experiencia de usuario",
            "interfaces",
            "accesibilidad",
        ],
    ),
    (
        "Product Management",
        ["product management", "producto", "producttank", "product design"],
    ),
    (
        "Digital Design",
        ["diseño digital", "digital design", "figma", "design systems", "diseno"],
    ),
    (
        "Digital Marketing",
        ["marketing", "meta ads", "tiktok", "content machine", "contenido", "seo"],
    ),
    (
        "Computer Vision",
        [
            "computer vision",
            "vision artificial",
            "visión artificial",
            "image recognition",
        ],
    ),
    (
        "Software Architecture",
        ["software architecture", "arquitectura", "microservices", "microservicios"],
    ),
    (
        "System Design",
        [
            "system design",
            "sistemas distribuidos",
            "distributed systems",
            "diseño de sistemas",
        ],
    ),
    (
        "AI Infrastructure",
        ["ai infrastructure", "gpu", "inferencia", "inference", "mlops", "llmops"],
    ),
    (
        "Cloud Scaling",
        ["cloud", "aws", "azure", "kubernetes", "scaling", "escalabilidad", "gcp"],
    ),
    (
        "Agentic Automation",
        ["agentic", "agentes", "agents", "automatizacion", "automatización", "n8n"],
    ),
    (
        "Workflow Integration",
        [
            "workflow",
            "integration",
            "integracion",
            "integración",
            "notion",
            "zapier",
            "n8n",
            "stripe",
            "power apps",
            "power automate",
        ],
    ),
    (
        "AI Video Editing",
        [
            "ai video",
            "video editing",
            "edicion de video",
            "edición de video",
            "runway",
            "sora",
        ],
    ),
    ("DevOps", ["devops", "ci/cd", "terraform", "docker", "platform engineering"]),
    (
        "Reliability Engineering (SRE)",
        ["sre", "reliability", "observability", "observabilidad", "incident"],
    ),
    (
        "AI Tooling",
        [
            "ai tooling",
            "cursor",
            "copilot",
            "lovable",
            "claude",
            "mcp",
            "herramientas de ia",
            "gemini",
        ],
    ),
    (
        "Hardware",
        [
            "hardware",
            "robotica",
            "robotics",
            "robot",
            "robots",
            "arduino",
            "esp32",
            "electronica",
            "mechatronics",
            "mecatronica",
            "iot",
            "embedded",
            "fpga",
        ],
    ),
    (
        "Networking",
        [
            "redes de computadoras",
            "redes informaticas",
            "redes y telecomunicaciones",
            "redes empresariales",
            "redes y servidores",
            "seguridad de redes",
            "network security",
            "protocolos de red",
            "enrutamiento",
            "conmutacion",
            "telecomunicaciones",
            "computer networks",
            "cisco",
            "ccna",
            "routing",
            "switching",
            "tcp/ip",
            "wifi",
        ],
    ),
    (
        "IT",
        [
            "tecnologias de la informacion",
            "information technology",
            "soporte tecnico",
            "helpdesk",
            "sysadmin",
            "administracion de sistemas",
            "gestion de ti",
            "infraestructura ti",
            "it essentials",
            "it service",
            "soporte ti",
            "itil",
            "sap hana",
            "sap s/4",
            "sap fiori",
            "erp",
        ],
    ),
]


def classify(text):
    import unicodedata, re

    text = (
        " "
        + unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
        + " "
    )
    matched = []
    for name, words in TOPICS:
        for word in words:
            word = (
                unicodedata.normalize("NFKD", word.lower())
                .encode("ascii", "ignore")
                .decode()
                .strip()
            )
            if re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", text):
                matched.append(name)
                break
    return matched
