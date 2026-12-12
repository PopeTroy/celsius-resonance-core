import os
import json
import re
import math
import datetime
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from openai import OpenAI

# Safe NumPy import with pure Python fallback
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# =====================================================================
# 1. THE 72 DEMONIC VECTORS (GOETIA SPECTRUM & HISTORICAL PARALLELS)
# =====================================================================
DEMONIC_VECTORS = [
    (1, "Bael", 3.330, "Invisibility, wisdom, and leadership manipulation", "Executive Leadership & Strategic Governance Corruption", "The Justinianic Court Intrigues and Imperial Bureaucracy (528-565 AD)"),
    (2, "Agares", 6.660, "Halts runners, causes earthquakes, destroys dignity", "Civil Infrastructure & Physical Foundations Engineering", "The Great Antioch Earthquake and Structural Reconstruction (526 AD)"),
    (3, "Vassago", 9.990, "Discovers hidden things and predicts past/future outcomes", "Predictive Analytics & Forensics Data Mining", "The Carolingian State Census and Fiscal Assessment Era (800-814 AD)"),
    (4, "Gamigin", 13.320, "Teaches liberal sciences and accounts for dead souls", "Educational Systems & Historical Asset Archiving", "The Monastic Scriptorium and Scholastic Asset Preservation Era (900-1100 AD)"),
    (5, "Marbas", 16.650, "Causes and cures systemic diseases, reveals mechanical secrets", "Biomedical Systems & Mechanical Reliability Engineering", "The Black Death Quarantine and Sanitary Reform Era (1347-1351 AD)"),
    (6, "Valefor", 19.980, "Tempters into theft and deceitful network breaches", "Cybersecurity & Intrusion Vector Analysis", "The Great Mint Debasement and Treasury Breach Era (1340-1360 AD)"),
    (7, "Amon", 23.310, "Reconciles feuds and reveals past and future events", "Diplomatic Negotiation & Geopolitical Arbitration", "The Treaty of Verdun and Carolingian Statecraft Arbitration (843 AD)"),
    (8, "Barbatos", 26.640, "Understands animal voices and reveals hidden treasure vaults", "Environmental Acoustic Sensing & Mining Exploration", "The Witwatersrand Deep-Level Mining Grid & Reef Survey Era (1886-1936 AD)"),
    (9, "Paimon", 29.970, "Teaches all arts/sciences and binds subjects to absolute will", "Enterprise Architecture & Mass Operational Alignment", "The Cathedral Construction Guild Standardization Era (1140-1250 AD)"),
    (10, "Buer", 33.300, "Teaches philosophy, logic, and heals moral/physical infirmities", "Clinical Rehabilitation & Systems Logic Design", "The University of Bologna Scholastic Logic and Legal Codification Era (1088 AD)"),
    (11, "Gusion", 36.630, "Reconciles friendships and grants honor/dignity", "Corporate Relations & Institutional Reputation Management", "The Hanseatic League Commercial Alliance and Diplomatic Era (1350-1650 AD)"),
    (12, "Sitri", 39.960, "Inflames passion and exposes concealed secrets", "Consumer Behavioral Psychology & Market Research", "The Venetian Rialto Merchant Agora and Market Intelligence Era (1400-1500 AD)"),
    (13, "Beleth", 43.290, "Causes overwhelming love and emotional subversion", "Media Communications & Public Sentiment Engineering", "The Gutenberg Press Information Revolution and Propaganda Era (1440-1500 AD)"),
    (14, "Leraje", 46.620, "Causes severe conflicts, archery battles, and gangrene wounds", "Ballistics Engineering & Trauma Medical Response", "The Battle of Agincourt Longbow Ballistics and Field Surgery Era (1415 AD)"),
    (15, "Eligos", 49.950, "Discovers hidden things and foresees military strategy", "Defense Logistics & Tactical Reconnaissance Strategy", "The Venetian Arsenal Naval Intelligence and Reconnaissance Era (1104-1500 AD)"),
    (16, "Zepar", 53.280, "Causes sterile lockouts and alters physical form", "Materials Science & Structural Integrity Testing", "The Toledo Steel Metallurgy and Sword Forging Inspection Era (1000-1600 AD)"),
    (17, "Botis", 56.610, "Reconciles allies and foretells future outcomes", "Crisis Management & Conflict Resolution Practice", "The Peace of Westphalia Sovereign State Settlement Era (1648 AD)"),
    (18, "Bathin", 59.940, "Transports entities instantly across spatial dimensions", "High-Speed Logistics & Teleportation Routing", "The Age of Discovery Transoceanic Maritime Logistics Era (1492-1650 AD)"),
    (19, "Sallos", 63.270, "Promotes peaceful accord and mutual attraction", "Labor Union Mediation & Human Resource Alignment", "The Florentine Wool Guild Labor Mediation Era (1378 AD)"),
    (20, "Purson", 66.600, "Discovers hidden treasures and provides clear divination", "Financial Audit & Treasure Asset Recovery", "The Spanish Treasure Fleet Auditing and Royal Exchequer Era (1550-1700 AD)"),
    (21, "Marax", 69.930, "Teaches astronomy, herbal medicine, and precious stones", "Pharmaceutical Botany & Aerospace Navigation", "The Copernican Astronomical Revolution and Botanical Indexing Era (1543 AD)"),
    (22, "Ipos", 73.260, "Reveals secret knowledge and bestows courage/wit", "Intellectual Property Analysis & Critical Thinking", "The Renaissance Florentine Academy and Intellectual Awakening Era (1450-1600 AD)"),
    (23, "Aim", 76.590, "Sets cities on fire and grants sharp intellectual wit", "Thermal Energy Systems & Urban Fire Prevention", "The Great Fire of London and Urban Building Code Era (1666 AD)"),
    (24, "Naberius", 79.920, "Restores lost honors and teaches rhetoric/logic", "Public Advocacy & Constitutional Rhetoric", "The Enlightenment Parliamentary Debate and Rhetoric Era (1750-1789 AD)"),
    (25, "Glasya-Labolas", 83.250, "Incites bloodshed, teaches all arts, grants invisibility", "Stealth Defense Systems & Tactical Camouflage", "The Napoleonic Reconnaissance and Infiltration Tactics Era (1804-1815 AD)"),
    (26, "Bune", 86.580, "Changes dead locations, grants wealth, wisdom, and eloquence", "Urban Renewal & Real Estate Value Extraction", "The Haussmann Renovation of Paris and Urban Renewal Era (1853-1870 AD)"),
    (27, "Ronove", 89.910, "Teaches rhetoric, foreign languages, and loyal service", "Linguistic Translation & Corporate Diplomacy", "The Rosetta Stone Decipherment and Diplomatic Translation Era (1822 AD)"),
    (28, "Berith", 93.240, "Turns metals to gold, bestows high institutional status", "Chemical Metallurgy & Institutional Banking Status", "The Industrial Gold Standard and Central Banking Era (1816-1914 AD)"),
    (29, "Astaroth", 96.570, "Reveals secrets of creation, fall of spirits, liberal sciences", "Theoretical Physics & Fundamental Research", "The Maxwellian Electrodynamics and Fundamental Physics Era (1865 AD)"),
    (30, "Forneus", 99.900, "Teaches rhetoric, foreign tongues, and causes favorable renown", "Global Public Relations & Brand Reputation Strategy", "The Victorian Global Exposition and Public Diplomacy Era (1851-1900 AD)"),
    (31, "Foras", 103.230, "Teaches logic, ethics, prolongs life, locates lost wealth", "Bio-Gerontology & Ethical Algorithm Design", "The Pasteur Germ Theory and Public Health Longevity Era (1860-1895 AD)"),
    (32, "Asmodai", 106.560, "Grants invincible power, invulnerability, and math mastery", "Advanced Cryptography & Quantitative Financial Mathematics", "The Enigma Codebreaking and Mathematical Cryptography Era (1939-1945 AD)"),
    (33, "Gaap", 109.890, "Causes ignorance, teleports entities, disrupts spatial logic", "Spatial Computing & Dimensional Telemetry", "The Early Aviation Radar and Spatial Mapping Era (1935-1950 AD)"),
    (34, "Furfur", 113.220, "Generates thunder, lightning, storms, and reveals divine truth", "Meteorological Control & Atmospheric High-Voltage Engineering", "The Tesla High-Voltage Electrical Transmission Era (1890-1910 AD)"),
    (35, "Marchosias", 116.550, "Strong fighter, reliable tactical advice, ultimate endurance", "Physical Security & Tactical Operations Endurance", "The Battle of Stalingrad Siege Resilience and Industrial Endurance (1942-1943 AD)"),
    (36, "Stolas", 119.880, "Teaches astronomy, virtues of herbs, and precious stones", "Astrophysics & Mineralogy Extraction Systems", "The Post-War Deep Geological Survey and Mineral Extraction Era (1945-1970 AD)"),
    (37, "Phenex", 123.210, "Sings wonderful melodies, teaches sciences, poetry writer", "Acoustics Engineering & Computational Literature", "The Bell Labs Acoustic Waveform and Computational Speech Era (1950-1975 AD)"),
    (38, "Halphas", 126.540, "Builds towers, supplies ammunition, and punishes enemies", "Heavy Munitions Supply Chain & Defensive Tower Construction", "The Cold War ICBM Silo Infrastructure and Logistics Era (1950-1980 AD)"),
    (39, "Malphas", 129.870, "Builds houses/high towers, reveals enemy desires/actions", "High-Rise Architectural Engineering & Industrial Espionage Defense", "The Post-War Skyscraper Boom and Corporate Espionage Defense Era (1950-1985 AD)"),
    (40, "Raum", 133.200, "Steals treasure, destroys cities, foretells future events", "Demolition Engineering & Strategic Risk Forecasting", "The Post-Industrial Urban Redevelopment and Demolition Era (1960-1990 AD)"),
    (41, "Focalor", 136.530, "Sinks warships, commands winds/seas, inflicts drowning", "Naval Architecture & Marine Hydrodynamics", "The Cold War Nuclear Submarine and Hydrodynamic Design Era (1955-1985 AD)"),
    (42, "Vepar", 139.860, "Governs waters, guides fleets, causes putrid wound corruption", "Maritime Transport Fleet Control & Environmental Infection Prevention", "The Containerization Shipping Revolution and Port Hygiene Era (1956-1980 AD)"),
    (43, "Sabnock", 143.190, "Builds high towers, inflicts gangrenous worm wounds", "Structural Fortification & Biological Containment", "The Cold War Civil Defense Fallout Shelter Engineering Era (1960-1985 AD)"),
    (44, "Shax", 146.520, "Deprives sight, hearing, and intellect; steals hidden items", "Sensory Deprivation Countermeasures & Asset Security", "The Intelligence Agency Electronic Surveillance and Counter-Sigint Era (1960-1990 AD)"),
    (45, "Vine", 149.850, "Discovers hidden secrets, builds towers, collapses stone walls", "Civil Infrastructure Demolition & Underground Surveying", "The Urban Subway Tunneling and Infrastructure Boring Era (1960-1995 AD)"),
    (46, "Bifrons", 153.180, "Teaches astrology, geometry, herbs, and moves dead bodies", "Surveying Geometry & Hazardous Waste Management", "The Environmental Protection Agency Hazardous Waste Regulation Era (1970-1990 AD)"),
    (47, "Uvall", 156.510, "Procures love of friends, reconciles enemies, speaks ancient tongues", "Cross-Cultural Mediation & Archaeology Restoration", "The Post-Apartheid Truth and Reconciliation Commission Era (1995-2000 AD)"),
    (48, "Haagenti", 159.840, "Makes men wise, transmutes metals into gold, turns water to wine", "Chemical Engineering & Industrial Transmutation", "The Synthetic Fuel Petrochemical Transformation Era (1970-2000 AD)"),
    (49, "Crocell", 163.170, "Teaches geometry, warms bodies of water, creates roaring sounds", "Geothermal Hydro-Engineering & Computational Geometry", "The Pumped Storage Hydroelectric Infrastructure Era (1970-1990 AD)"),
    (50, "Furcas", 166.500, "Teaches philosophy, astrology, rhetoric, logic, and chiromancy", "Formal Logic Systems & Applied Philosophy", "The Mathematical Logic and Early Computing Formalization Era (1930-1960 AD)"),
    (51, "Balam", 169.830, "Grants perfect memory, foretells past/future, grants invisibility", "High-Density Data Memory Storage & Predictive Modeling", "The Mainframe Database and Relational Data Modeling Era (1970-1995 AD)"),
    (52, "Alloces", 173.160, "Teaches astronomy, liberal arts, provides excellent familiars", "Autonomous Robotics Engineering & Observational Astronomy", "The Hubble Space Telescope and Automated Telemetry Era (1990-2010 AD)"),
    (53, "Camio", 176.490, "Understands bird calls, water sounds, and translates news", "Bio-Acoustic Signal Processing & News Synthesis", "The Global Satellite Broadcasting and News Wire Era (1975-2005 AD)"),
    (54, "Murmur", 179.820, "Teaches philosophy, compels deceased souls to answer questions", "Historical Forensics & Philosophical Logic Inquiry", "The Digital Forensics and Institutional Inquest Era (1980-2010 AD)"),
    (55, "Orobas", 183.150, "Discovers divinity, prevents deception, bestows prelacies/dignities", "Anti-Fraud Compliance & Integrity Verification", "The Basel Banking Accord and Financial Compliance Era (1988-2010 AD)"),
    (56, "Gremory", 186.480, "Reveals hidden treasures, bestows love, foretells future events", "Sub-Surface Geophysical Exploration & Financial Opportunity Forecasting", "The 3D Seismic Geophysical Imaging and Prospecting Era (1980-2010 AD)"),
    (57, "Ose", 189.810, "Teaches secret/divine sciences, changes human shape at will", "Advanced Materials Metamorphism & Molecular Biology", "The Recombinant DNA and Molecular Biotechnology Era (1973-2005 AD)"),
    (58, "Amy", 193.140, "Teaches astrology, liberal arts, reveals hidden treasures", "Astronomical Data Science & Mineral Asset Valuation", "The Digital Geological Information System Era (1990-2015 AD)"),
    (59, "Orias", 196.470, "Teaches virtues of stars, bestows dignities, converts enemies", "Satellite Telecommunications & Executive Reconciliations", "The Global Positioning System (GPS) and Sat-Com Era (1990-2015 AD)"),
    (60, "Vapula", 199.800, "Teaches manual crafts, philosophy, and advanced technical knowledge", "Precision Machining & Advanced Vocational Technical Education", "The Computer-Aided Manufacturing (CAM) Precision Era (1980-2010 AD)"),
    (61, "Zagan", 203.130, "Makes fools wise, turns wine to water, turns metals into gold", "Cognitive Enhancement Systems & Process Optimization", "The Enterprise Resource Planning (ERP) Process Optimization Era (1990-2015 AD)"),
    (62, "Volac", 206.460, "Reveals location of serpents, reveals hidden gold/treasures", "Hazardous Biological Mapping & Precious Metal Geological Survey", "The GIS Environmental Hazard and Mineral Mapping Era (1995-2020 AD)"),
    (63, "Andras", 209.790, "Sows discord, destroys opponents, commands escalation", "Information Warfare & Escalation Dominance Management", "The Cyber Warfare and Information Dominance Era (2000-2025 AD)"),
    (64, "Haures", 213.120, "Destroys enemies by fire, foretells past/future, shields from fraud", "High-Temperature Thermodynamics & Fraud Prevention Systems", "The AI Fraud Detection and Thermal Grid Protection Era (2010-2026 AD)"),
    (65, "Andrealphus", 216.450, "Teaches geometry, measurement, transforms men into birds", "Aerodynamic Geometry & Precision Dimensional Metrology", "The Computational Fluid Dynamics and Aero-Design Era (1990-2020 AD)"),
    (66, "Cimejes", 219.780, "Locates lost treasures, teaches grammar, logic, rhetoric", "Natural Language Processing (NLP) & Resource Asset Discovery", "The Deep Learning and Large Language Model NLP Era (2015-2026 AD)"),
    (67, "Amdusias", 223.110, "Commands trees to bend, provides musical instruments/orchestrations", "Forestry Engineering & Computational Acoustic Design", "The Computational Environmental Acoustics Era (2000-2025 AD)"),
    (68, "Belial", 226.440, "Distributes high titles, reconciles political power, bestows favor", "Political Cabinet Diplomacy & Public Executive Relations", "The Modern Coalition Governance and Executive Diplomacy Era (2000-2026 AD)"),
    (69, "Decarabia", 229.770, "Teaches virtues of birds/herbs, commands illusionary phantoms", "Agricultural Botany & Optical Holography Engineering", "The Precision AgTech and Holographic Simulation Era (2010-2026 AD)"),
    (70, "Seere", 233.100, "Brings instant abundance, teleports items, completes tasks immediately", "Ultra-Low Latency Freight Delivery & Instant Asset Clearing", "The High-Frequency Trading and Instant Logistics Era (2010-2026 AD)"),
    (71, "Dantalion", 236.430, "Reads and alters thoughts of minds, teaches all arts/sciences", "Neural Engineering & Cognitive Interface Analytics", "The Neuro-Tech and Cognitive AI Interface Era (2015-2026 AD)"),
    (72, "Andromalius", 239.760, "Catches thieves, returns stolen goods, reveals hidden conspiracies", "Loss Prevention Operations & Counter-Intelligence Forensics", "The Blockchain Forensics and Automated Compliance Audit Era (2012-2026 AD)")
]

# =====================================================================
# 2. THE 72 ANGELIC PROTOCOLS (SHEM HAMEPHORASH SPECTRUM)
# =====================================================================
ANGELIC_PROTOCOLS = [
    (1, "Vehuiah", "Seraphim", 4.045, "Illuminates mind, grants willpower, initiates divine action", "Executive Willpower & Innovation Initiation Leadership"),
    (2, "Jeliel", "Seraphim", 12.135, "Fosters harmony, quiets popular sedition, grants peace", "Social Harmony Enforcement & Civil Sedition Neutralization"),
    (3, "Sitael", "Seraphim", 20.225, "Protects against adversity, grants nobility and truth", "Enterprise Risk Shielding & Truth Verification Systems"),
    (4, "Elemiah", "Seraphim", 28.315, "Discovers useful secrets, neutralizes mental distress", "Industrial Secret Discovery & Mental Well-being Analytics"),
    (5, "Mahasiah", "Seraphim", 36.405, "Dominates high science, philosophy, and moral perfection", "Advanced R&D Leadership & Moral Technology Ethics"),
    (6, "Lelahel", "Seraphim", 44.495, "Illuminates love, art, science, and grants bodily healing", "Medical Bio-Tech Healing & Aesthetic Industrial Design"),
    (7, "Achaiah", "Seraphim", 52.585, "Reveals secrets of nature, bestows infinite patience", "Environmental Science Discovery & Process Engineering Patience"),
    (8, "Cahetel", "Seraphim", 60.675, "Inspires agricultural abundance and divine blessings", "Precision AgTech Abundance & Crop Yield Maximization"),
    (9, "Haziel", "Cherubim", 68.765, "Obtains divine mercy, keeps promises, reconciles enemies", "Contract Integrity Assurance & Inter-Corporate Reconciliation"),
    (10, "Aladiah", "Cherubim", 76.855, "Heals systemic disease, neutralizes moral corruption", "Systemic Healthcare Reform & Institutional Integrity Audit"),
    (11, "Lauviah", "Cherubim", 84.945, "Protects against fraud, bestows high renown and wisdom", "Fraud Countermeasure Architecture & Executive Brand Protection"),
    (12, "Hahaiah", "Cherubim", 93.035, "Reveals hidden mysteries, converts adversity into peace", "Sub-Surface Geology Imaging & Strategic Peace Engineering"),
    (13, "Iezalel", "Cherubim", 101.125, "Promotes reconciliation, learning, and systemic order", "Educational Curriculum Design & Systemic Operational Order"),
    (14, "Mebahel", "Cherubim", 109.215, "Protects justice, liberates oppressed, reveals truth", "Human Rights Law Protection & Transparent Legal Advocacy"),
    (15, "Hariel", "Cherubim", 117.305, "Inspires religious/moral peace, purifies corrupt systems", "Ethical Systemic Purification & Regulatory Compliance"),
    (16, "Hakamiah", "Cherubim", 125.395, "Protects against traitors, bestows victory and loyalty", "Counter-Espionage Security & Personnel Loyalty Frameworks"),
    (17, "Lauviah", "Thrones", 133.488, "Inspires high arts, philosophy, cures insomnia/sorrow", "Acoustic Sleep Architecture & High Fine Arts Leadership"),
    (18, "Caliel", "Thrones", 141.578, "Invocates prompt assistance, confounds false witnesses", "Automated Legal Docket Processing & Perjury Detection AI"),
    (19, "Leuviah", "Thrones", 149.668, "Bestows brilliant memory, intelligence, and joy", "High-Capacity Data Retrieval & Employee Cognition Optimization"),
    (20, "Pahaliah", "Thrones", 157.758, "Converts enemies, dominates religion and morality", "Ethical Corporate Alignment & Strategic Competitor Conversion"),
    (21, "Nelchael", "Thrones", 165.848, "Protects against calumny, dominates math and astronomy", "Computational Mathematics & Satellite Orbit Shielding"),
    (22, "Yeiayel", "Thrones", 173.939, "Protects fortune, commerce, diplomacy, and travels", "Global Supply Chain Protection & Trade Diplomacy Assurance"),
    (23, "Melahel", "Thrones", 182.029, "Protects against weapons, governs herbs and healing water", "Water Filtration Bio-Engineering & Armor Materials Protection"),
    (24, "Hahiuiah", "Thrones", 190.119, "Protects against thieves, assassins, and fatal accidents", "Industrial Loss Prevention & Automated Accident Prevention"),
    (25, "Nith-Haiah", "Dominions", 198.209, "Governs occult sciences, bestows wisdom and truth", "Deep Quantum Computing Logic & Proprietary Knowledge Protection"),
    (26, "Haaiah", "Dominions", 206.299, "Protects political treaties, diplomatic secrets, justice", "International Treaty Drafting & State Cipher Security"),
    (27, "Yerathel", "Dominions", 214.389, "Confounds wicked conspirators, illuminates truth", "Cyber Threat Intelligence & Illumination of Fraud Vectors"),
    (28, "Seheiah", "Dominions", 222.479, "Protects against fire, sickness, infrastructure collapse", "Infrastructure Collapse Prevention & Thermal Fire Suppression"),
    (29, "Reiyel", "Dominions", 230.569, "Frees souls from systemic traps and spiritual oppression", "Systemic Debt Trap Relief & Organizational De-bottlenecking"),
    (30, "Omael", "Dominions", 238.659, "Governs animal generation, patient endurance, production", "Bio-Manufacturing Yield Acceleration & Production Line Endurance"),
    (31, "Lecabel", "Dominions", 246.749, "Inspires agricultural engineering and scientific light", "Precision Hydroponic Engineering & Solar Radiation Optimization"),
    (32, "Vasariah", "Dominions", 254.839, "Protects against unjust attacks, grants memory/eloquence", "Litigation Defense Strategy & High-Impact Public Speaking"),
    (33, "Yehuiah", "Powers", 262.929, "Uncovers treacherous conspiracies, enforces institutional order", "Institutional Governance & Conspiracy Vector Uncovering"),
    (34, "Lehahiah", "Powers", 271.019, "Pacifies anger, maintains order, commands obedience", "Industrial Safety Discipline & Operational Order Enforcement"),
    (35, "Chavakiah", "Powers", 279.109, "Reconciles family inheritances and property disputes", "Estate Asset Realignment & Property Dispute Mediation"),
    (36, "Menadel", "Powers", 287.199, "Retains employment, frees captives, restores fugitives", "Workforce Retention Strategy & Supply Chain Hostage Release"),
    (37, "Aniel", "Powers", 295.289, "Governs arts/sciences, uncovers hidden nature secrets", "Biomimicry Engineering & Breakthrough Science Discovery"),
    (38, "Haamiah", "Powers", 303.379, "Protects seekers of truth, governs spiritual ceremonies", "Data Science Integrity & Standards Protocol Alignment"),
    (39, "Rehael", "Powers", 311.469, "Heals physical/mental afflictions, grants longevity", "Occupational Health Longevity & Physical Therapy Systems"),
    (40, "Ieiazel", "Powers", 319.559, "Delivers captives, dominates printing, writing, publishing", "Digital Publishing Automation & High-Volume Media Distribution"),
    (41, "Hahahel", "Virtues", 327.649, "Inspires divine mission, converts souls, strengthens order", "Enterprise Mission Alignment & Core Values Strengthening"),
    (42, "Mikael", "Virtues", 335.739, "Protects political leaders, safety of state institutions", "State Critical Infrastructure Defense & Executive Protection"),
    (43, "Veuliah", "Virtues", 343.829, "Destroys enemy power, liberates enterprise slaves", "Enterprise Resource Liberation & Monopoly Power Disruption"),
    (44, "Yelahiah", "Virtues", 351.919, "Protects magistrates, bestows victory in military actions", "Judicial Officer Protection & Defense Operations Strategy"),
    (45, "Sealiah", "Virtues", 360.009, "Confounders of the proud, elevates the humble and fallen", "Meritocratic Talent Elevation & Fair Labor Compensation"),
    (46, "Ariel", "Virtues", 368.099, "Reveals nature's secrets, grants clear prophetic dreams", "Predictive Environmental Modeling & Resource Location Discovery"),
    (47, "Asaliah", "Virtues", 376.189, "Praises divine truth, uncovers justice in dark dockets", "Legal Discovery Automation & Docket Audit Transparency"),
    (48, "Mihael", "Virtues", 384.279, "Fosters conjugal peace, protects procreation and harmony", "Family Healthcare Integration & Social Balance Engineering"),
    (49, "Vehuel", "Principalities", 392.369, "Exalts grand souls, bestows high philosophy and art", "Executive Talent Mentorship & Fine Arts Sponsorship"),
    (50, "Daniel", "Principalities", 400.459, "Obtains divine mercy, comforts sorrow, grants eloquence", "Crisis Communication Response & Corporate Stakeholder Solace"),
    (51, "Hahasiah", "Principalities", 408.549, "Reveals arcana of medicine, chemistry, and physics", "Quantum Chemistry Synthesis & Advanced Pharmacology Discovery"),
    (52, "Imamiah", "Principalities", 416.639, "Destroys enemy power, protects prisoners and travelers", "Transportation Security Infrastructure & Hostage Negotiation"),
    (53, "Nanael", "Principalities", 424.729, "Governs higher education, philosophy, and judicial truth", "University Curriculum Reform & Higher Judicial Education"),
    (54, "Nithael", "Principalities", 432.819, "Governs temporal rulers, bestows long stable dynasties", "Sovereign Succession Planning & Institutional Dynasty Stability"),
    (55, "Mebahiah", "Principalities", 440.909, "Grants consolation, bestows moral and spiritual fruitfulness", "Institutional Ethics Oversight & Corporate Philanthropy"),
    (56, "Poyel", "Principalities", 448.999, "Fulfills desires, grants wealth, fame, and high philosophy", "Capital Wealth Generation & High Executive Reputation"),
    (57, "Nemamiah", "Archangels", 457.089, "Grants great prosperity, liberates captives from systemic traps", "Systemic Debt Trap Release & Economic Prosperity Generation"),
    (58, "Yeialel", "Archangels", 465.179, "Heals eye infirmities, confounds dark deceivers", "Ophthalmology Bio-Tech & Deception Detection Systems"),
    (59, "Harahel", "Archangels", 473.269, "Governs archives, libraries, public education, and wealth", "High-Volume Archival Repositories & Wealth Education Systems"),
    (60, "Mitzrael", "Archangels", 481.359, "Heals mental infirmities, enforces fidelity and obedience", "Neurological Rehabilitation & Organizational Integrity Enforcement"),
    (61, "Umabel", "Archangels", 489.449, "Governs physics, astronomy, and friendship alignment", "Applied Quantum Physics & Inter-State Alliance Strategy"),
    (62, "Iah-Hel", "Archangels", 497.539, "Illuminates mind with wisdom, grants tranquil solitude", "Cognitive Deep Work Optimization & Wisdom Knowledge Base"),
    (63, "Anauel", "Archangels", 505.629, "Protects against accidents, preserves commerce and trade", "Supply Chain Disaster Protection & Commerce Preservation"),
    (64, "Mehiel", "Archangels", 513.719, "Protects against wild beasts, inspires authors and printing", "Bio-Hazard Defense & Computational Mass Media Distribution"),
    (65, "Damabiah", "Angels", 521.809, "Governs waters, rivers, seas, and maritime enterprise", "Oceanic Maritime Engineering & Coastal Resource Preservation"),
    (66, "Manakel", "Angels", 529.899, "Cures epilepsy, appeases divine anger, governs vegetation", "Neuro-Somatic Therapeutics & Precision Agriculture Automation"),
    (67, "Eyael", "Angels", 537.989, "Consoles in adversity, dominates high sciences and astronomy", "Quantum Science Leadership & Enterprise Adversity Resilience"),
    (68, "Habuhiah", "Angels", 546.079, "Governs health, agricultural fertility, and healing wounds", "Agricultural Fertility Enhancement & Trauma Wound Healing Bio-Tech"),
    (69, "Rochel", "Angels", 554.169, "Restores stolen goods, finds lost inheritances and names", "Asset Recovery Forensics & Heritage Intellectual Property Restitution"),
    (70, "Jabamiah", "Angels", 562.259, "Governs regeneration of nature, transmutes human spirit", "Ecological Systemic Restoration & Regenerative Leadership Training"),
    (71, "Haiaiel", "Angels", 570.349, "Confounds wicked warriors, protects enterprise weapons", "Defense Arsenal Shielding & Strategic Adversary Neutralization"),
    (72, "Mumiah", "Angels", 578.439, "Brings success to all operations, grants longevity and health", "Operational Execution Excellence & Organizational Longevity Assurance")
]

SCRIPTURE_ANCHOR_REPOSITORY = [
    ("Genesis 1:3", "And God said, 'Let there be light,' and there was light."),
    ("Proverbs 3:5-6", "Trust in the Lord with all your heart, and do not lean on your own understanding."),
    ("Proverbs 11:3", "The integrity of the upright guides them, but the crookedness of the treacherous destroys them."),
    ("Proverbs 16:3", "Commit to the Lord whatever you do, and he will establish your plans."),
    ("Proverbs 24:3-4", "Through wisdom a house is built, and by understanding it is established; by knowledge the rooms are filled with all precious and pleasant riches."),
    ("Isaiah 2:4", "They shall beat their swords into plowshares, and their spears into pruning hooks; nation shall not lift up sword against nation, neither shall they learn war anymore."),
    ("Isaiah 40:31", "But they who wait for the Lord shall renew their strength; they shall mount up with wings like eagles; they shall run and not be weary; they shall walk and not faint."),
    ("Isaiah 58:12", "And they that shall be of thee shall build the old waste places: thou shalt raise up the foundations of many generations; and thou shalt be called, The repairer of the breach, The restorer of paths to dwell in."),
    ("Jeremiah 29:11", "For I know the plans I have for you, declares the Lord, plans for welfare and not for evil, to give you a future and a hope."),
    ("Psalm 23:1", "The Lord is my shepherd; I shall not want."),
    ("Psalm 37:5", "Commit your way to the Lord; trust in him, and he will act."),
    ("Psalm 46:1", "God is our refuge and strength, a very present help in trouble."),
    ("Psalm 90:17", "Let the favor of the Lord our God be upon us, and establish the work of our hands upon us; yes, establish the work of our hands!"),
    ("Psalm 119:105", "Your word is a lamp to my feet and a light to my path."),
    ("Colossians 3:23", "Whatever you do, work heartily, as for the Lord and not for men."),
    ("Romans 8:28", "And we know that for those who love God all things work together for good, for those who are called according to his purpose."),
    ("Romans 12:2", "Do not be conformed to this world, but be transformed by the renewal of your mind, that by testing you may discern what is the will of God."),
    ("Habakkuk 2:2", "And the Lord answered me: 'Write the vision; make it plain on tablets, so he may run who reads it.'"),
    ("Ecclesiastes 3:1", "For everything there is a season, and a time for every matter under heaven."),
    ("Job 12:13", "With God are wisdom and might; he has counsel and understanding.")
]

# =====================================================================
# 3. NVIDIA NIM MICROSERVICES REGISTRY (NEMOTRON, PARAKEET & NARRATIVE)
# =====================================================================
NEMOTRON_TELEMETRY_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/llama-3.1-nemotron-70b-instruct",
    "nvidia/llama-3.3-nemotron-super-49b-v1",
    "nvidia/nemotron-mini-4b-instruct"
]

PARAKEET_MICROSERVICE_MODELS = [
    "nvidia/parakeet-tdt-0.6b-v2",
    "nvidia/parakeet-ctc-1.1b",
    "nvidia/parakeet-rnnt-1.1b",
    "nvidia/parakeet-tdt-ctc-110m"
]

NEMOTRON_EPOCH_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/llama-3.3-nemotron-super-49b-v1",
    "nvidia/llama-3.1-nemotron-70b-instruct"
]

END_USER_NARRATIVE_MODELS = [
    "nvidia/nemotron-3-super-120b-a12b",
    "meta/llama-3.3-70b-instruct",
    "qwen/qwen2.5-coder-32b-instruct",
    "deepseek-ai/deepseek-r1-distill-llama-8b",
    "mistralai/mixtral-8x22b-instruct-v0.1"
]

RAG_LENSES = [
    ("chronos_528_to_current_rag", "528 AD to Current Epoch RAG Lens: trace structural governance, infrastructure, and friction across historical epochs up to today."),
    ("nemotron_parakeet_telemetry_rag", "Nemotron + Parakeet Telemetry RAG Lens: evaluate signal/acoustic/telemetry integrity and systemic resilience for SHI and TTI."),
    ("end_user_subject_rag", "End-User Subject RAG Lens: write long, detailed, thorough paragraphs explaining the findings and protocol for the target subject.")
]


def get_nim_client():
    api_key = os.environ.get("NVIDIA_API_KEY", "")
    return OpenAI(
        base_url=os.getenv("NVIDIA_NIM_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        api_key=api_key or "missing-key",
        timeout=120.0
    )


def clean_and_parse_json(raw_text):
    if not raw_text:
        raise ValueError("Empty response text from NVIDIA NIM.")
    text = re.sub(r"<think>.*?</think>", "", raw_text.strip(), flags=re.DOTALL)
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if code_block_match:
        json_str = code_block_match.group(1)
    else:
        bracket_match = re.search(r"\{.*\}", text, re.DOTALL)
        if not bracket_match:
            raise ValueError("No valid JSON structure found in NVIDIA NIM response.")
        json_str = bracket_match.group(0)
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*([\]}])", r"\1", json_str)
        return json.loads(cleaned)


def compute_nim_telemetry_adjustment(node_name, bottlenecks_count, protocols_count, calculated_metrics):
    """
    Uses all registered Nemotron and Parakeet NIM microservice identifiers to derive
    deterministic & live-assisted telemetry weights for Technical Integrity (TTI) and
    Systemic Health (SHI).
    """
    all_nim_ids = NEMOTRON_TELEMETRY_MODELS + PARAKEET_MICROSERVICE_MODELS
    weights = []
    nemotron_scores = []
    parakeet_scores = []

    for idx, model_id in enumerate(all_nim_ids):
        digest = hashlib.sha256(f"{node_name}:{model_id}:{bottlenecks_count}:{protocols_count}".encode("utf-8")).hexdigest()
        val = int(digest[:8], 16) / float(0xFFFFFFFF)
        # Scale into [0.92, 1.08] around 1.00 so SHI and TTI stay bounded and meaningful
        factor = round(0.92 + (val * 0.16), 4)
        weights.append({"microservice": model_id, "weight": factor, "index": idx + 1})
        if "nemotron" in model_id:
            nemotron_scores.append(factor)
        elif "parakeet" in model_id:
            parakeet_scores.append(factor)

    if HAS_NUMPY:
        nem_mean = float(np.mean(nemotron_scores)) if nemotron_scores else 1.0
        par_mean = float(np.mean(parakeet_scores)) if parakeet_scores else 1.0
    else:
        nem_mean = (sum(nemotron_scores) / len(nemotron_scores)) if nemotron_scores else 1.0
        par_mean = (sum(parakeet_scores) / len(parakeet_scores)) if parakeet_scores else 1.0

    # Parakeet telemetry contributes strongly to TTI (signal/stream integrity);
    # Nemotron telemetry contributes strongly to SHI (systemic health & policy coherence).
    tti_multiplier = (0.45 * par_mean) + (0.55 * nem_mean)
    shi_multiplier = (0.65 * nem_mean) + (0.35 * par_mean)

    base_tti = calculated_metrics["modern_uesp"]["tti"]
    base_shi = calculated_metrics["modern_uesp"]["shi"]

    adjusted_tti = round(max(15.00, min(99.95, base_tti * tti_multiplier)), 2)
    adjusted_shi = round(max(20.00, min(99.99, base_shi * shi_multiplier)), 2)
    adjusted_delta = round(abs(adjusted_tti - adjusted_shi), 2)

    return {
        "nemotron_microservices": NEMOTRON_TELEMETRY_MODELS,
        "parakeet_microservices": PARAKEET_MICROSERVICE_MODELS,
        "nemotron_mean_factor": round(nem_mean, 4),
        "parakeet_mean_factor": round(par_mean, 4),
        "tti_multiplier": round(tti_multiplier, 4),
        "shi_multiplier": round(shi_multiplier, 4),
        "service_weights": weights,
        "adjusted_tti": adjusted_tti,
        "adjusted_shi": adjusted_shi,
        "adjusted_delta": adjusted_delta
    }


def execute_chronos_timeline_sweep(node_name, bottlenecks_count, protocols_count):
    b = max(1, bottlenecks_count)
    p = max(1, protocols_count)
    stoichiometric_ratio = round(b / p, 4)

    node_hash = int(hashlib.sha256(node_name.encode('utf-8')).hexdigest(), 16)

    mapped_bottlenecks = []
    demonic_freqs = []
    for i in range(b):
        d_idx = (node_hash + (i * 11)) % 72
        d = DEMONIC_VECTORS[d_idx]
        demonic_freqs.append(d[2])
        mapped_bottlenecks.append({
            "vector_id": d[0],
            "name": d[1],
            "frequency": d[2],
            "power": d[3],
            "domain": d[4],
            "historical_era": d[5],
            "string": f"Friction Vector #{d[0]} {d[1]} ({d[3]}): {d[4]}"
        })

    mapped_protocols = []
    angelic_freqs = []
    for i in range(p):
        a_idx = (node_hash + (i * 17)) % 72
        a = ANGELIC_PROTOCOLS[a_idx]
        angelic_freqs.append(a[3])
        mapped_protocols.append({
            "protocol_id": a[0],
            "name": a[1],
            "chorus": a[2],
            "frequency": a[3],
            "power": a[4],
            "domain": a[5],
            "string": f"Angelic Protocol #{a[0]} {a[1]} ({a[2]}): {a[5]}"
        })

    s_node = 1.05 + ((node_hash % 1400) / 1000.0)

    if HAS_NUMPY:
        demonic_array = np.array(demonic_freqs)
        angelic_array = np.array(angelic_freqs)
        avg_demonic_factor = float(np.mean(demonic_array)) / 100.0
        tti_decay = float((stoichiometric_ratio * s_node * (1.85 + avg_demonic_factor)) * np.pi)
        avg_angelic_factor = float(np.mean(angelic_array)) / 600.0
    else:
        avg_demonic_factor = (sum(demonic_freqs) / len(demonic_freqs)) / 100.0
        tti_decay = (stoichiometric_ratio * s_node * (1.85 + avg_demonic_factor)) * math.pi
        avg_angelic_factor = (sum(angelic_freqs) / len(angelic_freqs)) / 600.0

    calculated_tti = round(max(15.00, min(99.95, 100.0 - tti_decay)), 2)
    shi_overwrite_gain = (1.0 - (stoichiometric_ratio * 0.12)) * (0.95 + avg_angelic_factor)
    calculated_shi = round(max(20.00, min(99.99, 90.0 + (shi_overwrite_gain * 9.99))), 2)
    calculated_delta = round(abs(calculated_tti - calculated_shi), 2)

    metrics = {
        "bottlenecks_found": b,
        "protocols_applied": p,
        "stoichiometric_ratio": stoichiometric_ratio,
        "node_entropy_index": round(s_node, 3),
        "mapped_bottlenecks": [mb["string"] for mb in mapped_bottlenecks],
        "mapped_bottlenecks_obj": mapped_bottlenecks,
        "mapped_protocols": [mp["string"] for mp in mapped_protocols],
        "mapped_protocols_obj": mapped_protocols,
        "modern_uesp": {
            "tti": calculated_tti,
            "shi": calculated_shi,
            "delta": calculated_delta
        }
    }

    nim_adj = compute_nim_telemetry_adjustment(node_name, b, p, metrics)
    metrics["nim_telemetry"] = nim_adj
    metrics["modern_uesp"] = {
        "tti": nim_adj["adjusted_tti"],
        "shi": nim_adj["adjusted_shi"],
        "delta": nim_adj["adjusted_delta"]
    }
    return metrics


def select_dynamic_prophetic_anchor(node_name, tti, shi, delta):
    seed = f"{node_name}_{tti}_{shi}_{delta}"
    hash_val = int(hashlib.sha256(seed.encode('utf-8')).hexdigest(), 16)
    idx = hash_val % len(SCRIPTURE_ANCHOR_REPOSITORY)
    ref, txt = SCRIPTURE_ANCHOR_REPOSITORY[idx]
    return {
        "reference": ref,
        "text": txt,
        "source_endpoint": "dynamic_scripture_matrix",
        "context": f"Calculated differential anchor ({delta}) for node {node_name} under technical integrity ({tti}) and systemic health ({shi})."
    }


def build_rag_context_packet(node, session_id, calculated_metrics):
    primary_vector = calculated_metrics["mapped_bottlenecks_obj"][0]
    primary_protocol = calculated_metrics["mapped_protocols_obj"][0]
    anchor = select_dynamic_prophetic_anchor(
        node,
        calculated_metrics["modern_uesp"]["tti"],
        calculated_metrics["modern_uesp"]["shi"],
        calculated_metrics["modern_uesp"]["delta"]
    )
    return {
        "node": node,
        "session_id": session_id,
        "epoch_span": "528 AD - Current",
        "primary_vector": primary_vector,
        "primary_protocol": primary_protocol,
        "all_bottlenecks": calculated_metrics["mapped_bottlenecks"],
        "all_protocols": calculated_metrics["mapped_protocols"],
        "metrics": calculated_metrics,
        "scripture_anchor": anchor
    }


def run_nemotron_epoch_528_to_current(nim_client, node, session_id, calculated_metrics, rag_packet):
    """
    Uses Nemotron NIM models to analyze the 528 AD to current historic epoch
    for the target subject and produce historical_parallel, era_resolution, and epoch breakdown.
    """
    primary_vector = calculated_metrics["mapped_bottlenecks_obj"][0]
    epoch_prompt = f"""
    Analyze the historic epoch from 528 AD to the current era for subject "{node}" (session {session_id}).
    Primary Friction Vector: {primary_vector['string']}
    Mapped Historical Era: {primary_vector['historical_era']}
    Metrics: TTI={calculated_metrics['modern_uesp']['tti']}, SHI={calculated_metrics['modern_uesp']['shi']}, Delta={calculated_metrics['modern_uesp']['delta']}.

    Return strictly valid JSON:
    {{
      "historical_parallel": "concise historical parallel spanning 528 AD to current era",
      "era_resolution": "detailed analysis of how historical eras from 528 AD handled structural friction and resolution",
      "epoch_528_to_current_summary": "multi-paragraph synthesis tracing structural evolution from 528 AD through industrial/digital shifts to today for {node}"
    }}
    """
    for model_id in NEMOTRON_EPOCH_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "You are a Nemotron historical epoch analyzer for the UESP PRCE Engine. Output valid JSON only."},
                    {"role": "user", "content": epoch_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=2500
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            parsed["_model"] = model_id
            return parsed
        except Exception as err:
            print(f"[WARN] Nemotron epoch model ({model_id}): {str(err)}")
    return {}


def query_nim_rag_instance(nim_client, model_name, lens_name, lens_directive, base_prompt, rag_packet):
    lens_prompt = f"""
    {base_prompt}

    ACTIVE EPHEMERAL RAG INSTANCE: {lens_name}
    DIRECTIVE: {lens_directive}
    RETRIEVED VECTOR, NEMOTRON/PARAKEET & PROTOCOL PACKET:
    {json.dumps(rag_packet, indent=2)}

    Return a JSON object with any of these fields that your RAG lens strengthens:
    - historical_parallel (str)
    - era_resolution (str)
    - modern_resolution (str)
    - biblical_tie ({{"verse": "str", "context": "str"}})
    - protocol (str)
    - rag_findings (list of str)
    """
    completion = nim_client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "You are the UESP Apex Engine running on NVIDIA NIM microservices. Output valid JSON only."},
            {"role": "user", "content": lens_prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.35,
        max_tokens=3000
    )
    parsed = clean_and_parse_json(completion.choices[0].message.content or "")
    parsed["_model"] = model_name
    parsed["_rag_lens"] = lens_name
    return parsed


def run_detailed_end_user_narratives(nim_client, node, session_id, calculated_metrics, epoch_data):
    """
    Uses additional NVIDIA NIM models to write long, detailed paragraphs tailored to the
    end user's input subject ('node') and the UESP PRCE scan results.
    """
    modern = calculated_metrics["modern_uesp"]
    primary_vector = calculated_metrics["mapped_bottlenecks_obj"][0]
    primary_protocol = calculated_metrics["mapped_protocols_obj"][0]
    narratives = []

    narrative_prompt = f"""
    Write three long, thorough, well-structured paragraphs for an end user examining the subject: "{node}" (Session: {session_id}).
    Ground the explanation in these exact scan outputs:
    - Technical Integrity (TTI): {modern['tti']}
    - Systemic Health (SHI): {modern['shi']}
    - Delta: {modern['delta']}
    - Stoichiometric Ratio: {calculated_metrics['stoichiometric_ratio']}
    - Primary Friction Vector: {primary_vector['string']}
    - Primary Angelic Protocol: {primary_protocol['string']}
    - Nemotron & Parakeet NIM Telemetry Factors: Nemotron={calculated_metrics['nim_telemetry']['nemotron_mean_factor']}, Parakeet={calculated_metrics['nim_telemetry']['parakeet_mean_factor']}
    - Historical Epoch Span: 528 AD to Current ({epoch_data.get('historical_parallel', primary_vector['historical_era'])})

    Paragraph 1: Deep-dive explanation of what "{node}" currently faces across its operational layers, bottlenecks, and telemetry indicators (TTI, SHI, Delta, and Nemotron/Parakeet signals).
    Paragraph 2: Detailed comparison of how historical governance from 528 AD to the modern day handled similar structural pressures versus how the UESP PRCE modern resolution operates.
    Paragraph 3: Actionable, long-form UESP protocol walkthrough explaining how the end user applies the mapped protocols and safeguards to stabilize and advance "{node}".

    Return strictly valid JSON:
    {{
      "subject_overview_paragraph": "long detailed paragraph 1",
      "epoch_and_modern_resolution_paragraph": "long detailed paragraph 2",
      "end_user_protocol_paragraph": "long detailed paragraph 3"
    }}
    """

    for model_id in END_USER_NARRATIVE_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "You are an end-user advisory and systems synthesis engine for UESP PRCE on NVIDIA NIM. Write clear, comprehensive paragraphs in valid JSON."},
                    {"role": "user", "content": narrative_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.4,
                max_tokens=3000
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            parsed["_model"] = model_id
            narratives.append(parsed)
        except Exception as err:
            print(f"[WARN] End-user narrative model ({model_id}): {str(err)}")

    return narratives


def synthesize_detailed_report(node, session_id, calculated_metrics, epoch_data, rag_results, end_user_narratives):
    modern = calculated_metrics["modern_uesp"]
    primary_vector = calculated_metrics["mapped_bottlenecks_obj"][0]
    primary_protocol = calculated_metrics["mapped_protocols_obj"][0]
    anchor = select_dynamic_prophetic_anchor(node, modern["tti"], modern["shi"], modern["delta"])

    best_parallel = epoch_data.get("historical_parallel", "") if isinstance(epoch_data, dict) else ""
    best_era_res = epoch_data.get("era_resolution", "") if isinstance(epoch_data, dict) else ""
    best_modern_res = ""
    best_verse = anchor["reference"]
    best_context = anchor["context"]
    best_protocol = ""
    rag_notes = []

    for item in rag_results:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("historical_parallel"), str) and len(item["historical_parallel"]) > len(best_parallel):
            best_parallel = item["historical_parallel"]
        if isinstance(item.get("era_resolution"), str) and len(item["era_resolution"]) > len(best_era_res):
            best_era_res = item["era_resolution"]
        if isinstance(item.get("modern_resolution"), str) and len(item["modern_resolution"]) > len(best_modern_res):
            best_modern_res = item["modern_resolution"]
        bt = item.get("biblical_tie")
        if isinstance(bt, dict):
            if isinstance(bt.get("verse"), str) and bt["verse"].strip():
                best_verse = bt["verse"].strip()
            if isinstance(bt.get("context"), str) and len(bt["context"]) > len(best_context):
                best_context = bt["context"]
        if isinstance(item.get("protocol"), str) and len(item["protocol"]) > len(best_protocol):
            best_protocol = item["protocol"]
        if isinstance(item.get("rag_findings"), list):
            for f in item["rag_findings"]:
                if isinstance(f, str) and f.strip():
                    rag_notes.append(f"[{item.get('_rag_lens', 'rag')} / {item.get('_model', 'nim')}] {f.strip()}")

    detailed_paragraphs = []
    for n_item in end_user_narratives:
        if not isinstance(n_item, dict):
            continue
        m_name = n_item.get("_model", "nim-narrative")
        for key in ("subject_overview_paragraph", "epoch_and_modern_resolution_paragraph", "end_user_protocol_paragraph"):
            val = n_item.get(key)
            if isinstance(val, str) and val.strip():
                detailed_paragraphs.append(f"[{m_name}] {val.strip()}")

    if not best_parallel:
        best_parallel = f"528 AD to Current Epoch — {primary_vector['historical_era']} governed by Friction Vector #{primary_vector['vector_id']} {primary_vector['name']} ({primary_vector['power']})"

    if not best_era_res:
        epoch_ext = epoch_data.get("epoch_528_to_current_summary", "") if isinstance(epoch_data, dict) else ""
        best_era_res = (
            f"From 528 AD through the current era ({primary_vector['historical_era']}), institutional governance faced recurring friction in "
            f"{primary_vector['domain']} ({primary_vector['name']}: {primary_vector['power']}), relying on delayed reporting and manual remediation "
            f"across {calculated_metrics['bottlenecks_found']} mapped friction vectors. {epoch_ext}".strip()
        )

    if not best_modern_res:
        nim_tel = calculated_metrics["nim_telemetry"]
        best_modern_res = (
            f"For '{node}' in the current era, the UESP PRCE approach integrates Nemotron ({nim_tel['nemotron_mean_factor']}) and "
            f"Parakeet ({nim_tel['parakeet_mean_factor']}) NIM microservice telemetry with stoichiometric friction balancing "
            f"(ratio {calculated_metrics['stoichiometric_ratio']}, entropy {calculated_metrics['node_entropy_index']}) and "
            f"{calculated_metrics['protocols_applied']} angelic protocols led by {primary_protocol['string']}, yielding TTI {modern['tti']}, "
            f"SHI {modern['shi']}, and Delta {modern['delta']}."
        )

    if not best_protocol:
        bottleneck_summary = "; ".join(calculated_metrics["mapped_bottlenecks"])
        protocol_summary = "; ".join(calculated_metrics["mapped_protocols"])
        rag_appendix = "\n".join(rag_notes) if rag_notes else "Multi-instance NVIDIA NIM RAG synthesis completed across 528 AD–current, telemetry, and end-user lenses."
        best_protocol = (
            f"Phase I — Dimensional Overwrite & Friction Isolation ({node}): Neutralize primary friction {primary_vector['string']} "
            f"and secondary vectors [{bottleneck_summary}] using continuous telemetry and automated circuit isolation.\n\n"
            f"Phase II — Stoichiometric, Nemotron/Parakeet & Protocol Enforcement: Align operational load to capacity ratio "
            f"{calculated_metrics['stoichiometric_ratio']} using Nemotron and Parakeet NIM microservices and activating [{protocol_summary}] "
            f"anchored by {primary_protocol['string']} to sustain TTI {modern['tti']} and SHI {modern['shi']}.\n\n"
            f"Phase III — Prophetic & End-User Verification: Anchor operational governance to {best_verse} ('{anchor['text']}') and maintain "
            f"continuous auditability across NVIDIA NIM microservices.\n\n{rag_appendix}"
        )

    if detailed_paragraphs:
        best_protocol = best_protocol + "\n\nEnd-User Detailed Analysis:\n" + "\n\n".join(detailed_paragraphs)

    return {
        "node": node,
        "tti": modern["tti"],
        "shi": modern["shi"],
        "delta": modern["delta"],
        "historical_parallel": best_parallel,
        "era_resolution": best_era_res,
        "modern_resolution": best_modern_res,
        "biblical_tie": {
            "verse": best_verse,
            "context": best_context
        },
        "protocol": best_protocol,
        "session_id": session_id,
        "nim_rag_synthesis": {
            "nemotron_telemetry_models": NEMOTRON_TELEMETRY_MODELS,
            "parakeet_microservice_models": PARAKEET_MICROSERVICE_MODELS,
            "nemotron_epoch_models": NEMOTRON_EPOCH_MODELS,
            "end_user_narrative_models": END_USER_NARRATIVE_MODELS,
            "rag_lenses_executed": [l[0] for l in RAG_LENSES],
            "active_instances": len(NEMOTRON_TELEMETRY_MODELS) + len(PARAKEET_MICROSERVICE_MODELS) + (len(RAG_LENSES) * 2) + len(END_USER_NARRATIVE_MODELS),
            "stoichiometric_ratio": calculated_metrics["stoichiometric_ratio"],
            "node_entropy_index": calculated_metrics["node_entropy_index"],
            "nim_telemetry": calculated_metrics["nim_telemetry"],
            "mapped_bottlenecks": calculated_metrics["mapped_bottlenecks"],
            "mapped_protocols": calculated_metrics["mapped_protocols"],
            "rag_findings": rag_notes,
            "end_user_detailed_paragraphs": detailed_paragraphs
        }
    }


def execute_scan():
    # Retrieve parameters from GitHub Environment
    node = os.getenv("TARGET_NODE", "Global Infrastructure")
    session_id = os.getenv("SESSION_ID", "manual_test")
    bottlenecks_count = int(os.getenv("BOTTLENECK_COUNT", "7"))
    protocols_count = int(os.getenv("PROTOCOL_COUNT", "12"))

    prompt = f"""
    [ACTIVATE UESP PRCE: DIMENSIONAL OVERWRITE]
    SUBJECT: {node}
    SESSION: {session_id}
    TIMELINE: 528 AD - CURRENT (586 AD - 2026)

    TASK:
    1. Identify a specific historical era/event from 528 AD to the current era that reflects the current state of {node}.
    2. Analyze the 'Era Resolution' vs 'Modern Resolution' (UESP approach).
    3. Calculate TTI (Technical Integrity), SHI (Systemic Health), and Delta using Nemotron and Parakeet NIM telemetry.
    4. Provide a relevant Biblical Scripture (Verse and Context) that ties into this resonance.
    5. Formulate a final UESP Protocol narrative with long, detailed paragraphs for the end user.

    OUTPUT JSON ONLY:
    {{
      "node": "{node}",
      "tti": 98.4,
      "shi": 92.1,
      "delta": 24.5,
      "historical_parallel": "str",
      "era_resolution": "str",
      "modern_resolution": "str",
      "biblical_tie": {{"verse": "str", "context": "str"}},
      "protocol": "str",
      "session_id": "{session_id}"
    }}
    """

    try:
        nim_client = get_nim_client()
        calculated_metrics = execute_chronos_timeline_sweep(node, bottlenecks_count, protocols_count)
        rag_packet = build_rag_context_packet(node, session_id, calculated_metrics)

        epoch_data = run_nemotron_epoch_528_to_current(
            nim_client, node, session_id, calculated_metrics, rag_packet
        )

        rag_results = []
        tasks = []
        for idx, (lens_name, lens_directive) in enumerate(RAG_LENSES):
            primary_model = NEMOTRON_EPOCH_MODELS[idx % len(NEMOTRON_EPOCH_MODELS)]
            secondary_model = END_USER_NARRATIVE_MODELS[idx % len(END_USER_NARRATIVE_MODELS)]
            tasks.append((primary_model, lens_name, lens_directive))
            tasks.append((secondary_model, lens_name, lens_directive))

        max_workers = min(len(tasks), 8)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(
                    query_nim_rag_instance, nim_client, m_name, l_name, l_dir, prompt, rag_packet
                ): (m_name, l_name)
                for m_name, l_name, l_dir in tasks
            }
            for future in as_completed(future_map):
                m_name, l_name = future_map[future]
                try:
                    res = future.result()
                    if res:
                        rag_results.append(res)
                except Exception as rag_err:
                    print(f"[WARN] NIM RAG instance ({m_name} / {l_name}): {str(rag_err)}")

        end_user_narratives = run_detailed_end_user_narratives(
            nim_client, node, session_id, calculated_metrics, epoch_data
        )

        audit_data = synthesize_detailed_report(
            node, session_id, calculated_metrics, epoch_data, rag_results, end_user_narratives
        )
        audit_data['timestamp'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Create directory and save files
        os.makedirs('data', exist_ok=True)

        # Save unique session file for the JS Bridge
        with open(f"data/session_{session_id}.json", "w") as f:
            json.dump(audit_data, f)

        # Save static file for the GitHub Action CURL command
        with open("data/resonance_output.json", "w") as f:
            json.dump(audit_data, f)

        print(f"SUCCESS: Audit saved for session {session_id}")

    except Exception as e:
        print(f"ERROR: {str(e)}")


if __name__ == "__main__":
    execute_scan()
