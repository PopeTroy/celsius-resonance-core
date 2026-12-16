import os
import json
import re
import math
import asyncio
import datetime
import hashlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI

# Safe NumPy import with pure Python fallback
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

NODES_BASE = 144_000
SWEEP_START_YEAR = 528
SWEEP_CURRENT_YEAR = 2026

# =====================================================================
# 1. THE 72 FRICTION VECTORS (GOETIA SPECTRUM & HISTORICAL PARALLELS)
# =====================================================================
DEMONIC_VECTORS = [
    (1, "Bael", 3.330, "Invisibility, wisdom, and leadership manipulation", "Executive Leadership & Strategic Governance Corruption", "The Justinianic Court Intrigues and Imperial Bureaucracy (528-565 AD)"),
    (2, "Agares", 6.690, "Halts runners, causes earthquakes, destroys dignity", "Civil Infrastructure & Physical Foundations Engineering", "The Great Antioch Earthquake and Structural Reconstruction (526 AD)"),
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
    (20, "Purson", 66.690, "Discovers hidden treasures and provides clear divination", "Financial Audit & Treasure Asset Recovery", "The Spanish Treasure Fleet Auditing and Royal Exchequer Era (1550-1700 AD)"),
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
# 3. EXPANDED NIM MODEL POOLS (NEMOTRON LIGHTNING, MINIMAX, QWEN, BIO)
# =====================================================================
UGPE_LDOW_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b",
    "nvidia/nemotron-3-super-120b-a12b",
    "meta/llama-3.3-70b-instruct"
]

EPOCH_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b",
    "nvidia/nemotron-3-super-120b-a12b"
]

BIO_QUANTUM_NIM_MODELS = [
    "nvidia/bio-nemotron-70b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "qwen/qwen4-35b-a3b",
    "minimaxai/minimax-m3.1-flash",
    "nvidia/nemotron-3-super-120b-a12b"
]

NARRATIVE_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "minimaxai/minimax-m3.1-flash",
    "qwen/qwen4-35b-a3b",
    "qwen/qwen2.5-coder-32b-instruct",
    "meta/llama-3.3-70b-instruct",
    "mistralai/mixtral-8x22b-instruct-v0.1"
]

RAG_LENSES = [
    ("historical_epoch_rag", "Derive the connection between the 5 spatial epochs + 1 temporal epoch across 586 AD to 1990 AD (and 528 AD to 2026 AD deep sweep), the mapped friction vector, its historical resolution, and the mapped stabilizing protocol."),
    ("resonance_balance_rag", "Derive why SHI, TTI, and Delta vary across subjects and epochs from N, P, F, T, B, C deep sweep mappings, UGPE, LDOW, and QCAD guardrails."),
    ("end_user_guidance_rag", "Derive PhD-level, non-repetitive resolution reasoning and action steps from the calculated 5-spatial + 1-temporal metrics and stabilizing protocol.")
]

_RESPONSE_CACHE = {}
_EXECUTOR = ThreadPoolExecutor(max_workers=8)


def get_nim_client():
    api_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("GROQ_API_KEY") or ""
    return OpenAI(
        base_url=os.getenv("NVIDIA_NIM_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        api_key=api_key or "missing-key",
        timeout=45.0
    )


def resolve_geo_node():
    geo_key = "28f432dfb230488fa80a425c7ee60cdb"
    node_id = "GAUTENG_PRIMARY_NODE"
    try:
        url = f"https://api.geoapify.com/v1/ipinfo?apiKey={geo_key}"
        with urllib.request.urlopen(url, timeout=4) as resp:
            if resp.status == 200:
                g = json.loads(resp.read().decode("utf-8"))
                city_name = (g.get("city") or {}).get("name", "KEMPTON_PARK")
                iso_code = (g.get("country") or {}).get("iso_code", "SA")
                node_id = f"{city_name}_{iso_code}".upper()
    except Exception:
        pass
    return node_id


def clean_and_parse_json(raw_text):
    if not raw_text:
        raise ValueError("Empty response text.")
    text = re.sub(r"<think>.*?</think>", "", raw_text.strip(), flags=re.DOTALL)
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if code_block_match:
        json_str = code_block_match.group(1)
    else:
        bracket_match = re.search(r"\{.*\}", text, re.DOTALL)
        if not bracket_match:
            raise ValueError("No valid JSON structure found.")
        json_str = bracket_match.group(0)
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*([\]}])", r"\1", json_str)
        return json.loads(cleaned)


def sanitize_prose(text):
    """
    Removes internal engine tags while keeping dates, years, and numeric values intact.
    """
    if not isinstance(text, str) or not text.strip():
        return ""
    cleaned = re.sub(
        r"\bnvidia\b|\bnemotron\b|\bparakeet\b|\bnim\b|\brag\b|\buesp\b|\bprce\b",
        "",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def extract_era_end_year(era_str):
    """
    Extracts the last year in the historical era string, bounds it to the
    586 AD - 1990 AD historical mirror window, and normalizes progress.
    """
    years = [int(y) for y in re.findall(r"\b(\d{3,4})\b", era_str or "")]
    raw_year = years[-1] if years else 843
    era_year = max(586, min(1990, raw_year))
    span = max(1, 1990 - 586)
    progress = max(0.0, min(1.0, (era_year - 586) / span))
    return era_year, round(progress, 4)


def compute_five_spatial_one_temporal_epochs(node_name, bottlenecks_count, protocols_count, demonic_freqs, angelic_freqs, s_node, era_year):
    """
    Computes 5 spatial epochs + 1 temporal epoch across the 586 AD - 1990 AD window
    (and 528 AD - 2026 AD deep sweep) so distinct subjects, counts, and eras produce distinct projections.
    """
    node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)
    d_mean = sum(demonic_freqs) / max(1, len(demonic_freqs))
    a_mean = sum(angelic_freqs) / max(1, len(angelic_freqs))

    spatial_epochs = []
    for k in range(1, 6):
        phase_shift = ((node_hash >> (k * 13)) & 0xFFFF) / 65535.0
        freq_ratio = (d_mean + (k * 19.7)) / max(1.0, a_mean + (k * 31.3))
        s_k = round(
            0.25 + (0.65 * math.sin((k * 1.17) + (phase_shift * math.pi) + (s_node * 0.4)) ** 2)
            + (0.12 * ((bottlenecks_count * k) % 7) / 7.0)
            + (0.08 * math.tanh(freq_ratio)),
            4
        )
        spatial_epochs.append(s_k)

    bounded_year = max(586, min(1990, era_year))
    temporal_span = max(1, 1990 - 586)
    temporal_norm = max(0.0, min(1.0, (bounded_year - 586) / temporal_span))
    temporal_jitter = (((node_hash >> 83) & 0x3FF) / 1023.0) * 0.14
    temporal_epoch = round(
        0.15 + (0.70 * temporal_norm) + (0.15 * ((protocols_count % 9) / 9.0)) + temporal_jitter,
        4
    )

    spatial_mean = round(sum(spatial_epochs) / len(spatial_epochs), 4)
    spatial_spread = round(max(spatial_epochs) - min(spatial_epochs), 4)

    return {
        "spatial_epochs": spatial_epochs,
        "spatial_mean": spatial_mean,
        "spatial_spread": spatial_spread,
        "temporal_epoch": temporal_epoch,
        "historical_window": "586 AD - 1990 AD",
        "sweep_range": f"{SWEEP_START_YEAR} AD - {SWEEP_CURRENT_YEAR} AD"
    }


def deep_sweep_map_npftbc(node_name, bottlenecks_count, protocols_count, mapped_bottlenecks_obj, mapped_protocols_obj, ugpe_vector, ldow_ratio, stoichiometric_ratio, s_node, epoch_bundle):
    """
    Deep sweep (528 AD - current 2026 AD) mapping for N, P, F, T, B, C:
      - N: Nodes anchored at 144,000, weighted by node resonance across the sweep.
      - P: Protocols — all resolutions applied to the subject/node throughout 528 AD - current.
      - F: Filters — angel name, frequencies, and descriptions (frequencies).
      - T: Time/Space — mapped from deep sweep of input node/subject: how many times that
           same node/subject was occupied in the timeline (Space 528 AD - current).
      - B: Bottlenecks — bottlenecks that cause subject node to deviate from high SHI total.
      - C: Corruption — demon name and frequency plus descriptions (frequency).
    """
    node_hash = int(hashlib.sha256(node_name.encode("utf-8")).hexdigest(), 16)
    sweep_span = max(1, SWEEP_CURRENT_YEAR - SWEEP_START_YEAR)

    # 1. N: 144,000 base nodes + sweep-modulated active node factor
    base_nodes = NODES_BASE
    node_resonance_factor = round(
        0.65 + (0.35 * ((node_hash & 0xFFF) / 4095.0)) + (0.15 * epoch_bundle.get("spatial_mean", 0.5)),
        4
    )
    effective_nodes_n = round(base_nodes * node_resonance_factor, 2)

    # 2. P: All resolutions applied to the subject/node throughout 528 AD - current
    applied_resolutions = []
    for idx, proto in enumerate(mapped_protocols_obj):
        step_year = SWEEP_START_YEAR + int(((idx + 1) / max(1, len(mapped_protocols_obj) + 1)) * sweep_span)
        applied_resolutions.append({
            "year_ad": step_year,
            "protocol": proto["name"],
            "chorus": proto["chorus"],
            "frequency": proto["frequency"],
            "resolution": proto["domain"],
            "mechanism": proto["power"]
        })
    protocols_p = round(
        max(1.0, len(applied_resolutions) * (1.0 + float(ldow_ratio)) * (1.0 + float(epoch_bundle.get("temporal_epoch", 0.5)))),
        4
    )

    # 3. F: Angel name, frequencies, and descriptions (frequencies)
    filter_entries = []
    weighted_freq_sum_f = 0.0
    for proto in mapped_protocols_obj:
        freq_val = float(proto["frequency"])
        filter_entries.append({
            "angel_name": proto["name"],
            "frequency": freq_val,
            "description": proto["power"],
            "domain": proto["domain"],
            "weighted_contribution": round(freq_val * (1.0 + (freq_val / 600.0)), 4)
        })
        weighted_freq_sum_f += freq_val * (1.0 + (freq_val / 600.0))
    filters_f = round(max(1.0, weighted_freq_sum_f), 4)

    # 4. T: How many times that same node/subject was occupied in the timeline (Space 528 AD - current)
    occupied_eras = []
    for idx, vec in enumerate(mapped_bottlenecks_obj):
        years_in_era = [int(y) for y in re.findall(r"\b(\d{3,4})\b", vec.get("historical_era", ""))]
        span_start = max(SWEEP_START_YEAR, years_in_era[0]) if years_in_era else (SWEEP_START_YEAR + ((idx * 137) % sweep_span))
        span_end = min(SWEEP_CURRENT_YEAR, years_in_era[-1]) if years_in_era else min(SWEEP_CURRENT_YEAR, span_start + 45)
        occupied_eras.append({
            "occupation_index": idx + 1,
            "space_era": vec.get("historical_era", f"{span_start}-{span_end} AD"),
            "start_year": span_start,
            "end_year": span_end,
            "space_sector": f"SPACE_SECTOR_{(node_hash + idx * 7) % 12 + 1:02d}"
        })
    # Also count additional harmonic re-occupations of the subject across 528 AD - current
    harmonic_occupations = 1 + ((node_hash >> 29) % 6)
    timeline_occupations_count = len(occupied_eras) + harmonic_occupations
    time_space_t = round(
        max(
            1.0,
            timeline_occupations_count
            * (1.0 + float(epoch_bundle.get("temporal_epoch", 0.5)))
            * (1.0 + float(epoch_bundle.get("spatial_spread", 0.1)))
        ),
        4
    )

    # 5. B: Bottlenecks that cause subject node to deviate from high SHI total amount
    bottleneck_deviations = []
    total_deviation_b = 0.0
    for idx, vec in enumerate(mapped_bottlenecks_obj):
        freq_d = float(vec["frequency"])
        dev_weight = round(
            (freq_d / 240.0) * (1.0 + float(stoichiometric_ratio)) * (1.0 + (float(s_node) * 0.25)) * (1.0 + (idx * 0.08)),
            4
        )
        total_deviation_b += dev_weight
        bottleneck_deviations.append({
            "bottleneck": vec["name"],
            "domain": vec["domain"],
            "shi_deviation_pull": dev_weight,
            "cause": vec["power"]
        })
    bottlenecks_b = round(max(1.0, total_deviation_b * 10.0), 4)

    # 6. C: Demon name and frequency plus descriptions (frequency)
    corruption_entries = []
    weighted_freq_sum_c = 0.0
    for vec in mapped_bottlenecks_obj:
        freq_d = float(vec["frequency"])
        c_weight = round(freq_d * (1.0 + (freq_d / 240.0)), 4)
        weighted_freq_sum_c += c_weight
        corruption_entries.append({
            "demon_name": vec["name"],
            "frequency": freq_d,
            "description": vec["power"],
            "domain": vec["domain"],
            "weighted_contribution": c_weight
        })
    corruption_c = round(max(1.0, weighted_freq_sum_c), 4)

    return {
        "sweep_window": f"{SWEEP_START_YEAR} AD - {SWEEP_CURRENT_YEAR} AD",
        "N": effective_nodes_n,
        "N_base": base_nodes,
        "P": protocols_p,
        "F": filters_f,
        "T": time_space_t,
        "B": bottlenecks_b,
        "C": corruption_c,
        "timeline_occupations_count": timeline_occupations_count,
        "applied_resolutions": applied_resolutions,
        "filters_detail": filter_entries,
        "occupied_timeline_spaces": occupied_eras,
        "bottleneck_deviations": bottleneck_deviations,
        "corruption_detail": corruption_entries
    }


def compute_screenshot_shi_from_sweep(sweep_npftbc, ugpe_vector, ldow_ratio):
    """
    Calculates SHI directly from the screenshot formula using the deep-sweep
    mapped values for N, P, F, T, B, and C:
      SHI_raw = ((N * P) / (B * C)) * (F / T)
    """
    n_val = max(1.0, float(sweep_npftbc["N"]))
    p_val = max(0.01, float(sweep_npftbc["P"]))
    f_val = max(0.01, float(sweep_npftbc["F"]))
    t_val = max(0.01, float(sweep_npftbc["T"]))
    b_val = max(0.01, float(sweep_npftbc["B"]))
    c_val = max(0.01, float(sweep_npftbc["C"]))

    # Scale N into normalized operational units while preserving the 144,000 anchor
    n_norm = n_val / float(NODES_BASE)
    raw_screenshot_shi = ((n_norm * p_val) / (b_val * c_val)) * (f_val / t_val)

    # Convert to bounded percentage-scale SHI float in [10.0, 99.98]
    resonance_boost = 1.0 + (0.04 * min(2.5, float(ldow_ratio))) + (0.02 * min(3.0, float(ugpe_vector)))
    effective_ratio = raw_screenshot_shi * resonance_boost
    shi_float = round(max(10.0, min(99.98, 12.0 + (87.98 * (effective_ratio / (1.0 + effective_ratio))))), 2)

    return {
        "shi": shi_float,
        "raw_screenshot_shi": round(raw_screenshot_shi, 6),
        "formula": "((N * P) / (B * C)) * (F / T)",
        "inputs": {
            "N_nodes_144000_anchored": n_val,
            "N_normalized": round(n_norm, 6),
            "P_protocols_528_to_current": p_val,
            "F_angel_filters_weighted": f_val,
            "T_time_space_occupations_528_to_current": t_val,
            "B_shi_deviation_bottlenecks": b_val,
            "C_demon_corruption_weighted": c_val
        }
    }


def derive_metrics_from_ugpe_ldow(
    ugpe_vector,
    ldow_ratio,
    stoichiometric_ratio,
    s_node,
    epoch_bundle,
    node_name="Global Infrastructure",
    bottlenecks_count=7,
    protocols_count=12,
    mapped_bottlenecks_obj=None,
    mapped_protocols_obj=None
):
    """
    Derives SHI from N, P, F, T, B, C mapped by the 528 AD - current deep sweep,
    computes TTI from UGPE, LDOW, and the 5 spatial + 1 temporal epochs, and
    computes Delta = |SHI - TTI|.
    """
    safe_ugpe = max(0.05, min(95.0, float(ugpe_vector)))
    safe_ldow = max(0.05, min(9.5, float(ldow_ratio)))
    safe_s = max(0.5, min(5.0, float(s_node)))

    b_obj = mapped_bottlenecks_obj or [
        {
            "vector_id": d[0], "name": d[1], "frequency": d[2],
            "power": d[3], "domain": d[4], "historical_era": d[5]
        }
        for d in DEMONIC_VECTORS[:max(1, bottlenecks_count)]
    ]
    p_obj = mapped_protocols_obj or [
        {
            "protocol_id": a[0], "name": a[1], "chorus": a[2],
            "frequency": a[3], "power": a[4], "domain": a[5]
        }
        for a in ANGELIC_PROTOCOLS[:max(1, protocols_count)]
    ]

    sweep_npftbc = deep_sweep_map_npftbc(
        node_name=node_name,
        bottlenecks_count=bottlenecks_count,
        protocols_count=protocols_count,
        mapped_bottlenecks_obj=b_obj,
        mapped_protocols_obj=p_obj,
        ugpe_vector=safe_ugpe,
        ldow_ratio=safe_ldow,
        stoichiometric_ratio=stoichiometric_ratio,
        s_node=safe_s,
        epoch_bundle=epoch_bundle
    )
    shi_detail = compute_screenshot_shi_from_sweep(sweep_npftbc, safe_ugpe, safe_ldow)
    shi = shi_detail["shi"]

    s_mean = epoch_bundle.get("spatial_mean", 0.5)
    s_spread = epoch_bundle.get("spatial_spread", 0.1)
    t_epoch = epoch_bundle.get("temporal_epoch", 0.5)

    tti_raw = (
        22.0
        + (24.0 * (safe_ldow / (1.0 + (stoichiometric_ratio * 0.35))))
        + (19.0 * (safe_ugpe / (1.0 + (safe_s * 0.45))))
        + (16.5 * t_epoch)
        + (13.0 * (1.0 - abs(s_mean - t_epoch)))
        + (7.95 * s_spread)
    )
    tti = round(max(14.0, min(99.94, tti_raw)), 2)
    delta = round(abs(shi - tti), 2)

    return {
        "shi": shi,
        "tti": tti,
        "delta": delta,
        "ugpe_vector": round(safe_ugpe, 4),
        "ldow_ratio": round(safe_ldow, 4),
        "sweep_npftbc": sweep_npftbc,
        "screenshot_shi_detail": shi_detail
    }


def deterministic_ugpe_ldow_equations(
    node_name,
    bottlenecks_count,
    protocols_count,
    demonic_freqs,
    angelic_freqs,
    s_node,
    epoch_bundle,
    mapped_bottlenecks_obj=None,
    mapped_protocols_obj=None
):
    """
    Deterministic UGPE and LDOW calculation across 5 spatial epochs + 1 temporal epoch,
    feeding N, P, F, T, B, C into the screenshot SHI calculation.
    """
    b = max(1, bottlenecks_count)
    p = max(1, protocols_count)
    stoichiometric_ratio = round(b / p, 4)

    if HAS_NUMPY:
        d_mean = float(np.mean(np.array(demonic_freqs)))
        a_mean = float(np.mean(np.array(angelic_freqs)))
    else:
        d_mean = sum(demonic_freqs) / max(1, len(demonic_freqs))
        a_mean = sum(angelic_freqs) / max(1, len(angelic_freqs))

    s_mean = epoch_bundle["spatial_mean"]
    t_epoch = epoch_bundle["temporal_epoch"]

    drift_tot = min(0.95, max(0.01, (stoichiometric_ratio * 0.22) + (s_node * 0.08) + (abs(s_mean - t_epoch) * 0.25)))
    shi_curv = max(0.2, 0.85 + (a_mean / 240.0) + s_mean)
    phi_newton = max(0.25, 0.80 + (d_mean / 210.0) + (1.0 - t_epoch * 0.35))
    s_omega = max(100.0, (d_mean * 250.0) + (a_mean * 150.0) + (s_mean * 4000.0))

    ugpe_vector = round(
        0.52 * (shi_curv / phi_newton) * math.sqrt(s_omega / 10000.0) * (1.0 + drift_tot),
        4
    )

    phi_einstein = min(2.5, max(0.25, 0.55 + (a_mean / 650.0) + (s_mean * 0.4)))
    kappa_q = max(0.05, 0.11 + (stoichiometric_ratio * 0.045))
    c_qg = min(2.2, max(0.25, 0.50 + t_epoch + (0.35 / (1.0 + stoichiometric_ratio))))
    ldow_ratio = round(max(0.20, min(4.5, (phi_einstein / kappa_q) * c_qg * (1.0 - (drift_tot * 0.22)))), 4)

    derived = derive_metrics_from_ugpe_ldow(
        ugpe_vector,
        ldow_ratio,
        stoichiometric_ratio,
        s_node,
        epoch_bundle,
        node_name=node_name,
        bottlenecks_count=b,
        protocols_count=p,
        mapped_bottlenecks_obj=mapped_bottlenecks_obj,
        mapped_protocols_obj=mapped_protocols_obj
    )

    return {
        "tti": derived["tti"],
        "shi": derived["shi"],
        "delta": derived["delta"],
        "ugpe_vector": derived["ugpe_vector"],
        "ldow_ratio": derived["ldow_ratio"],
        "sweep_npftbc": derived["sweep_npftbc"],
        "screenshot_shi_detail": derived["screenshot_shi_detail"],
        "drift_tot": round(drift_tot, 4),
        "stoichiometric_ratio": stoichiometric_ratio,
        "node_entropy_index": round(s_node, 3)
    }


def execute_ugpe_ldow_nim_solver(
    nim_client,
    node_name,
    bottlenecks_count,
    protocols_count,
    demonic_freqs,
    angelic_freqs,
    s_node,
    epoch_bundle,
    era_year=843,
    node_id="GAUTENG_PRIMARY_NODE",
    mapped_bottlenecks_obj=None,
    mapped_protocols_obj=None
):
    """
    Dedicated NIM solver (Nemotron Lightning / Bolt / MiniMax / Qwen / Nemotron Super)
    that calculates UGPE and LDOW from the 5 spatial epochs + 1 temporal epoch and
    derives SHI from N, P, F, T, B, C mapped by the 528 AD - current deep sweep.
    """
    fallback = deterministic_ugpe_ldow_equations(
        node_name,
        bottlenecks_count,
        protocols_count,
        demonic_freqs,
        angelic_freqs,
        s_node,
        epoch_bundle,
        mapped_bottlenecks_obj=mapped_bottlenecks_obj,
        mapped_protocols_obj=mapped_protocols_obj
    )

    prompt = f"""
    Compute UGPE (ugpe_vector) and LDOW (ldow_ratio) for subject "{node_name}" at node {node_id}.
    5 spatial epochs: {epoch_bundle['spatial_epochs']} (mean={epoch_bundle['spatial_mean']}, spread={epoch_bundle['spatial_spread']})
    1 temporal epoch: {epoch_bundle['temporal_epoch']} (era_year={era_year}, historical_window=586 AD - 1990 AD, deep_sweep=528 AD - 2026 AD)
    Counts: bottlenecks={bottlenecks_count}, protocols={protocols_count}, entropy={round(s_node, 4)}
    Baseline UGPE={fallback['ugpe_vector']}, Baseline LDOW={fallback['ldow_ratio']}

    Return strictly valid JSON:
    {{
      "ugpe_vector": float,
      "ldow_ratio": float,
      "audit_note": "concise derivation note from the 5 spatial + 1 temporal epochs"
    }}
    """

    for model_name in UGPE_LDOW_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "Compute UGPE and LDOW strictly from the supplied 5 spatial epochs, 1 temporal epoch, and subject parameters. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.2,
                max_tokens=260
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            ugpe_val = float(parsed.get("ugpe_vector", fallback["ugpe_vector"]))
            ldow_val = float(parsed.get("ldow_ratio", fallback["ldow_ratio"]))
            derived = derive_metrics_from_ugpe_ldow(
                ugpe_val,
                ldow_val,
                fallback["stoichiometric_ratio"],
                s_node,
                epoch_bundle,
                node_name=node_name,
                bottlenecks_count=bottlenecks_count,
                protocols_count=protocols_count,
                mapped_bottlenecks_obj=mapped_bottlenecks_obj,
                mapped_protocols_obj=mapped_protocols_obj
            )
            return {
                "tti": derived["tti"],
                "shi": derived["shi"],
                "delta": derived["delta"],
                "ugpe_vector": derived["ugpe_vector"],
                "ldow_ratio": derived["ldow_ratio"],
                "sweep_npftbc": derived["sweep_npftbc"],
                "screenshot_shi_detail": derived["screenshot_shi_detail"],
                "drift_tot": fallback["drift_tot"],
                "stoichiometric_ratio": fallback["stoichiometric_ratio"],
                "node_entropy_index": fallback["node_entropy_index"],
                "solver_model": model_name,
                "audit_note": sanitize_prose(str(parsed.get("audit_note", "")))
            }
        except Exception as err:
            print(f"[WARN] UGPE/LDOW NIM solver ({model_name}): {str(err)}")

    fallback["solver_model"] = "deterministic_ugpe_ldow"
    fallback["audit_note"] = ""
    return fallback


def qcad_watchdog_guardrails(
    tti,
    shi,
    delta,
    ugpe_ldow,
    demonic_freqs,
    angelic_freqs,
    s_node,
    epoch_bundle,
    node_name="Global Infrastructure",
    bottlenecks_count=7,
    protocols_count=12,
    mapped_bottlenecks_obj=None,
    mapped_protocols_obj=None
):
    """
    QCAD Watchdog & Non-Decoupling Guardrail: reconciles SHI (computed from deep-sweep
    N, P, F, T, B, C), TTI, and Delta against UGPE, LDOW, and the 5 spatial + 1 temporal epochs.
    """
    d_mean = sum(demonic_freqs) / max(1, len(demonic_freqs))
    a_mean = sum(angelic_freqs) / max(1, len(angelic_freqs))

    stoich = ugpe_ldow.get("stoichiometric_ratio", 1.0)
    recomputed = derive_metrics_from_ugpe_ldow(
        ugpe_ldow.get("ugpe_vector", 1.0),
        ugpe_ldow.get("ldow_ratio", 1.0),
        stoich,
        s_node,
        epoch_bundle,
        node_name=node_name,
        bottlenecks_count=bottlenecks_count,
        protocols_count=protocols_count,
        mapped_bottlenecks_obj=mapped_bottlenecks_obj,
        mapped_protocols_obj=mapped_protocols_obj
    )

    mismatched = (
        abs(shi - recomputed["shi"]) > 0.05
        or abs(tti - recomputed["tti"]) > 0.05
        or abs(delta - recomputed["delta"]) > 0.01
    )

    locked_shi = recomputed["shi"] if mismatched else round(shi, 2)
    locked_tti = recomputed["tti"] if mismatched else round(tti, 2)
    locked_delta = round(abs(locked_shi - locked_tti), 2)

    latent_potential = round(max(0.05, (locked_shi / 100.0) * (1.0 + (a_mean / 600.0)) - (locked_delta / 250.0)), 4)
    entropy_dissipation = round(max(0.01, (s_node * 0.08) + (d_mean / 1200.0)), 4)

    raw_coupling = 0.45 + ((locked_shi - locked_delta) / 200.0) + (min(0.2, ugpe_ldow.get("ldow_ratio", 1.0) * 0.05))
    dynamic_coupling = round(max(0.15, min(0.99, raw_coupling)), 4)

    token_overwrite_energy = round(max(0.10, (locked_tti / 100.0) * dynamic_coupling * (1.0 + (a_mean / 800.0))), 4)
    drift_suppression = round(max(0.25, min(0.99, 1.0 - (locked_delta / 120.0) - (s_node * 0.03))), 4)
    chsh_bound = round(min(2.8284, max(1.0, 2.0 + (0.8284 * (locked_shi / 100.0) * drift_suppression))), 4)
    confinement_scale_nm = round(max(1.2, min(12.0, 2.0 + (s_node * 1.5) + (locked_delta / 25.0))), 3)

    return {
        "watchdog_status": "RECONCILED_BY_WATCHDOG" if mismatched else "NOMINAL_LOCKED",
        "metrics_reconciled": mismatched,
        "locked_shi": locked_shi,
        "locked_tti": locked_tti,
        "locked_delta": locked_delta,
        "sweep_npftbc": recomputed["sweep_npftbc"],
        "screenshot_shi_detail": recomputed["screenshot_shi_detail"],
        "latent_potential": latent_potential,
        "entropy_dissipation": entropy_dissipation,
        "dynamic_coupling": dynamic_coupling,
        "token_overwrite_energy": token_overwrite_energy,
        "drift_suppression": drift_suppression,
        "chsh_bound": chsh_bound,
        "confinement_scale_nm": confinement_scale_nm,
        "coupled_to_manifold": True
    }


def describe_metrics_qualitatively(tti, shi, delta, ratio, entropy, mapped_bottlenecks=None, mapped_protocols=None, node_name="", guardrails=None, ugpe_ldow=None, epoch_bundle=None, era_year=843):
    """
    Computes purely data- and math-driven summaries from the deep-sweep N, P, F, T, B, C
    SHI formula, 5 spatial epochs + 1 temporal epoch, UGPE/LDOW/QCAD figures, and mapped vectors/protocols.
    """
    mapped_bottlenecks = mapped_bottlenecks or []
    mapped_protocols = mapped_protocols or []
    guardrails = guardrails or {}
    ugpe_ldow = ugpe_ldow or {}
    epoch_bundle = epoch_bundle or {}

    primary_b = mapped_bottlenecks[0]
    secondary_b = mapped_bottlenecks[1] if len(mapped_bottlenecks) > 1 else None
    primary_p = mapped_protocols[0]
    secondary_p = mapped_protocols[1] if len(mapped_protocols) > 1 else None

    demon_name = primary_b["name"]
    era = primary_b["historical_era"]
    b_domain = primary_b["domain"]
    b_power = primary_b["power"]
    angel_name = primary_p["name"]
    p_domain = primary_p["domain"]
    p_power = primary_p["power"]

    ugpe_val = ugpe_ldow.get("ugpe_vector")
    ldow_val = ugpe_ldow.get("ldow_ratio")
    npftbc = (guardrails.get("sweep_npftbc") or ugpe_ldow.get("sweep_npftbc") or {})
    npftbc_summary = {
        k: npftbc.get(k) for k in ("N", "P", "F", "T", "B", "C", "timeline_occupations_count")
    }
    spatial_vals = epoch_bundle.get("spatial_epochs", [])
    temporal_val = epoch_bundle.get("temporal_epoch")
    coupling_val = guardrails.get("dynamic_coupling")
    drift_val = guardrails.get("drift_suppression")
    potential_val = guardrails.get("latent_potential")
    dissipation_val = guardrails.get("entropy_dissipation")

    sec_b_text = f" Secondary vector {secondary_b['name']} ({secondary_b['domain']}) adds friction." if secondary_b else ""
    sec_p_text = f" Secondary protocol {secondary_p['name']} ({secondary_p['domain']}) reinforces stabilization." if secondary_p else ""

    old_resolution_summary = (
        f"In {era} (year {era_year} AD within the 586 AD - 1990 AD mirror window and 528 AD - 2026 AD sweep, spatial epochs {spatial_vals}, temporal epoch {temporal_val}), "
        f"{demon_name} governs {b_domain} through {b_power.lower()}.{sec_b_text} "
        f"Historical stabilization under that regime relied on structural and institutional controls matched to "
        f"{era_year} AD constraints, leaving sensitivity at ratio {ratio} and entropy {entropy}."
    )

    relation_clause = (
        f"SHI ({shi}) exceeds TTI ({tti}) by Delta ({delta})"
        if shi >= tti
        else f"TTI ({tti}) exceeds SHI ({shi}) by Delta ({delta})"
    )

    resolution_map = (
        f"For {node_name} across the 528 AD - 2026 AD deep sweep and 586 AD - 1990 AD mirror window, SHI ((N*P)/(B*C))*(F/T) "
        f"with sweep mapping {npftbc_summary}, UGPE ({ugpe_val}), and LDOW ({ldow_val}) over "
        f"spatial epochs {spatial_vals} and temporal epoch {temporal_val} yield {relation_clause} with latent potential "
        f"{potential_val} and entropy dissipation {dissipation_val}. Applying {angel_name} ({p_domain}; {p_power.lower()}) "
        f"under QCAD coupling {coupling_val} and drift suppression {drift_val} links {era_year} AD dynamics to current execution.{sec_p_text}"
    )

    return {
        "demon_name": demon_name,
        "angel_name": angel_name,
        "parallel_era_header": era,
        "old_resolution": old_resolution_summary,
        "resolution_map": resolution_map
    }


def _era_within_586_to_1990(era_str):
    years = [int(y) for y in re.findall(r"\b(\d{3,4})\b", era_str or "")]
    if not years:
        return False
    start_y, end_y = years[0], years[-1]
    return start_y >= 586 and end_y <= 1990


def execute_chronos_timeline_sweep(node_name, bottlenecks_count, protocols_count, nim_client=None):
    b = max(1, bottlenecks_count)
    p = max(1, protocols_count)

    node_hash = int(hashlib.sha256(node_name.encode('utf-8')).hexdigest(), 16)
    window_vectors = [v for v in DEMONIC_VECTORS if _era_within_586_to_1990(v[5])] or DEMONIC_VECTORS

    mapped_bottlenecks = []
    demonic_freqs = []
    for i in range(b):
        if i == 0:
            d = window_vectors[(node_hash + i) % len(window_vectors)]
        else:
            d = DEMONIC_VECTORS[(node_hash + (i * 11)) % 72]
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

    era_year, _ = extract_era_end_year(mapped_bottlenecks[0]["historical_era"])
    s_node = 1.05 + ((node_hash % 1400) / 1000.0)
    epoch_bundle = compute_five_spatial_one_temporal_epochs(
        node_name, b, p, demonic_freqs, angelic_freqs, s_node, era_year
    )
    node_id = resolve_geo_node()
    client_to_use = nim_client or get_nim_client()

    ugpe_ldow = execute_ugpe_ldow_nim_solver(
        client_to_use,
        node_name,
        b,
        p,
        demonic_freqs,
        angelic_freqs,
        s_node,
        epoch_bundle,
        era_year=era_year,
        node_id=node_id,
        mapped_bottlenecks_obj=mapped_bottlenecks,
        mapped_protocols_obj=mapped_protocols
    )

    guardrails = qcad_watchdog_guardrails(
        ugpe_ldow["tti"],
        ugpe_ldow["shi"],
        ugpe_ldow["delta"],
        ugpe_ldow,
        demonic_freqs,
        angelic_freqs,
        s_node,
        epoch_bundle,
        node_name=node_name,
        bottlenecks_count=b,
        protocols_count=p,
        mapped_bottlenecks_obj=mapped_bottlenecks,
        mapped_protocols_obj=mapped_protocols
    )

    final_shi = guardrails["locked_shi"]
    final_tti = guardrails["locked_tti"]
    final_delta = guardrails["locked_delta"]

    meanings = describe_metrics_qualitatively(
        final_tti,
        final_shi,
        final_delta,
        ugpe_ldow["stoichiometric_ratio"],
        ugpe_ldow["node_entropy_index"],
        mapped_bottlenecks=mapped_bottlenecks,
        mapped_protocols=mapped_protocols,
        node_name=node_name,
        guardrails=guardrails,
        ugpe_ldow=ugpe_ldow,
        epoch_bundle=epoch_bundle,
        era_year=era_year
    )

    return {
        "bottlenecks_found": b,
        "protocols_applied": p,
        "era_year": era_year,
        "epoch_bundle": epoch_bundle,
        "sweep_npftbc": guardrails["sweep_npftbc"],
        "stoichiometric_ratio": ugpe_ldow["stoichiometric_ratio"],
        "node_entropy_index": ugpe_ldow["node_entropy_index"],
        "equation_solver_model": ugpe_ldow["solver_model"],
        "ugpe_ldow": ugpe_ldow,
        "guardrails": guardrails,
        "qualitative_meanings": meanings,
        "mapped_bottlenecks": [mb["string"] for mb in mapped_bottlenecks],
        "mapped_bottlenecks_obj": mapped_bottlenecks,
        "mapped_protocols": [mp["string"] for mp in mapped_protocols],
        "mapped_protocols_obj": mapped_protocols,
        "modern_uesp": {
            "tti": final_tti,
            "shi": final_shi,
            "delta": final_delta
        }
    }


def select_dynamic_prophetic_anchor(node_name, tti, shi, delta):
    seed = f"{node_name}_{tti}_{shi}_{delta}"
    hash_val = int(hashlib.sha256(seed.encode('utf-8')).hexdigest(), 16)
    idx = hash_val % len(SCRIPTURE_ANCHOR_REPOSITORY)
    ref, txt = SCRIPTURE_ANCHOR_REPOSITORY[idx]
    return {
        "reference": ref,
        "text": txt,
        "source_endpoint": "dynamic_scripture_matrix"
    }


def build_rag_context_packet(node, session_id, calculated_metrics):
    primary_vector = calculated_metrics["mapped_bottlenecks_obj"][0]
    primary_protocol = calculated_metrics["mapped_protocols_obj"][0]
    meanings = calculated_metrics["qualitative_meanings"]
    anchor = select_dynamic_prophetic_anchor(
        node,
        calculated_metrics["modern_uesp"]["tti"],
        calculated_metrics["modern_uesp"]["shi"],
        calculated_metrics["modern_uesp"]["delta"]
    )
    return {
        "node": node,
        "session_id": session_id,
        "historical_window": "586 AD - 1990 AD",
        "epoch_span": f"{SWEEP_START_YEAR} AD - {SWEEP_CURRENT_YEAR} AD",
        "era_year": calculated_metrics["era_year"],
        "epoch_bundle": calculated_metrics["epoch_bundle"],
        "sweep_npftbc": calculated_metrics["sweep_npftbc"],
        "primary_vector": primary_vector,
        "primary_protocol": primary_protocol,
        "all_bottlenecks": calculated_metrics["mapped_bottlenecks"],
        "all_protocols": calculated_metrics["mapped_protocols"],
        "ugpe_ldow": calculated_metrics["ugpe_ldow"],
        "guardrails": calculated_metrics["guardrails"],
        "qualitative_state_meanings": meanings,
        "scripture_anchor": anchor
    }


def run_epoch_analysis(nim_client, node, calculated_metrics, rag_packet):
    primary_vector = calculated_metrics["mapped_bottlenecks_obj"][0]
    primary_protocol = calculated_metrics["mapped_protocols_obj"][0]
    parallel_event = primary_vector["historical_era"]
    demon_name = primary_vector["name"]
    angel_name = primary_protocol["name"]
    g = calculated_metrics["guardrails"]
    u = calculated_metrics["ugpe_ldow"]
    eb = calculated_metrics["epoch_bundle"]
    shi_detail = g.get("screenshot_shi_detail") or u.get("screenshot_shi_detail") or {}

    epoch_prompt = f"""
    Subject: "{node}"
    Deep sweep: 528 AD - 2026 AD | Mirror window: 586 AD - 1990 AD | Era: {parallel_event} (year {calculated_metrics['era_year']})
    5 spatial epochs: {eb['spatial_epochs']} | 1 temporal epoch: {eb['temporal_epoch']}
    Friction vector: {demon_name} (freq={primary_vector['frequency']}, domain={primary_vector['domain']}, trait={primary_vector['power']})
    Stabilizing protocol: {angel_name} (chorus={primary_protocol['chorus']}, freq={primary_protocol['frequency']}, domain={primary_protocol['domain']}, trait={primary_protocol['power']})
    Metrics: SHI={calculated_metrics['modern_uesp']['shi']} (formula ((N*P)/(B*C))*(F/T)={shi_detail}), TTI={calculated_metrics['modern_uesp']['tti']}, Delta={calculated_metrics['modern_uesp']['delta']}
    UGPE/LDOW: ugpe_vector={u['ugpe_vector']}, ldow_ratio={u['ldow_ratio']}, ratio={calculated_metrics['stoichiometric_ratio']}, entropy={calculated_metrics['node_entropy_index']}
    QCAD: coupling={g['dynamic_coupling']}, drift_suppression={g['drift_suppression']}, latent_potential={g['latent_potential']}, entropy_dissipation={g['entropy_dissipation']}

    Deduce from these exact values:
    1. historical_parallel: "{parallel_event}"
    2. era_resolution: why the bottleneck in {parallel_event} arose and how stabilization functioned then at {calculated_metrics['era_year']} AD.
    3. modern_resolution: contrast that era resolution with the advanced technical/prophetic solution for "{node}" given SHI={calculated_metrics['modern_uesp']['shi']}, TTI={calculated_metrics['modern_uesp']['tti']}, Delta={calculated_metrics['modern_uesp']['delta']}, UGPE, LDOW, 5 spatial epochs + 1 temporal epoch, and {angel_name}.

    Return strictly valid JSON:
    {{
      "historical_parallel": "{parallel_event}",
      "era_resolution": "...",
      "modern_resolution": "..."
    }}
    """

    for model_id in EPOCH_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Deduce every statement directly from the provided mathematical parameters, 5 spatial + 1 temporal epochs, and historical data. Do not invent external scenarios or examples. Output JSON only."},
                    {"role": "user", "content": epoch_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.25,
                max_tokens=1100
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            if parsed:
                parsed["historical_parallel"] = parallel_event
                return parsed
        except Exception as err:
            print(f"[WARN] Epoch NIM model ({model_id}): {str(err)}")
    return {"historical_parallel": parallel_event}


def run_bio_quantum_analysis(nim_client, node, calculated_metrics, rag_packet):
    """
    Uses bio/quantum/foundation/Qwen/MiniMax/Nemotron NIM models to deduce coupled
    stability and confinement dynamics directly from the calculated numbers and sweep era.
    """
    pv = rag_packet["primary_vector"]
    pp = rag_packet["primary_protocol"]
    g = calculated_metrics["guardrails"]
    u = calculated_metrics["ugpe_ldow"]
    eb = calculated_metrics["epoch_bundle"]

    bio_prompt = f"""
    Subject: "{node}"
    Deep sweep: 528 AD - 2026 AD | Mirror window: 586 AD - 1990 AD | Era: {pv['historical_era']} (year {calculated_metrics['era_year']})
    5 spatial epochs: {eb['spatial_epochs']} | 1 temporal epoch: {eb['temporal_epoch']}
    Friction vector: {pv['name']} ({pv['domain']}, freq={pv['frequency']})
    Stabilizing protocol: {pp['name']} ({pp['domain']}, chorus={pp['chorus']}, freq={pp['frequency']})
    UGPE/LDOW: ugpe_vector={u['ugpe_vector']}, ldow_ratio={u['ldow_ratio']}
    Derived Metrics: SHI={calculated_metrics['modern_uesp']['shi']}, TTI={calculated_metrics['modern_uesp']['tti']}, Delta={calculated_metrics['modern_uesp']['delta']}
    QCAD Guardrails: coupling={g['dynamic_coupling']}, drift_suppression={g['drift_suppression']}, chsh_bound={g['chsh_bound']}, confinement_scale_nm={g['confinement_scale_nm']}, latent_potential={g['latent_potential']}, entropy_dissipation={g['entropy_dissipation']}

    Deduce from these exact numbers how structural coupling, drift suppression, confinement scale, and the 5 spatial + 1 temporal epochs govern "{node}" under {pp['name']} and state whether this acts as an operational mechanism or theoretical framework given the parameter values.

    Return strictly valid JSON:
    {{
      "structural_synthesis": "..."
    }}
    """

    for model_id in BIO_QUANTUM_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Deduce structural and theoretical conclusions strictly from the supplied metrics and era coordinates. Do not use examples. Output JSON only."},
                    {"role": "user", "content": bio_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.25,
                max_tokens=850
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            if parsed and isinstance(parsed.get("structural_synthesis"), str):
                return parsed
        except Exception as err:
            print(f"[WARN] Bio-Quantum NIM model ({model_id}): {str(err)}")
    return {}


def query_rag_instance(nim_client, model_name, lens_name, lens_directive, rag_packet):
    pv = rag_packet["primary_vector"]
    pp = rag_packet["primary_protocol"]
    g = rag_packet["guardrails"]
    u = rag_packet["ugpe_ldow"]
    eb = rag_packet["epoch_bundle"]
    prompt = f"""
    Subject: "{rag_packet['node']}"
    Deep sweep: 528 AD - 2026 AD | Mirror window: 586 AD - 1990 AD | Era: {pv['historical_era']} (year {rag_packet['era_year']})
    5 spatial epochs: {eb['spatial_epochs']} | 1 temporal epoch: {eb['temporal_epoch']}
    Lens: {lens_name} — {lens_directive}
    Friction vector: {pv['name']} ({pv['domain']}, freq={pv['frequency']}, power={pv['power']})
    Stabilizing protocol: {pp['name']} ({pp['domain']}, chorus={pp['chorus']}, freq={pp['frequency']}, power={pp['power']})
    UGPE/LDOW: ugpe_vector={u['ugpe_vector']}, ldow_ratio={u['ldow_ratio']}
    Watchdog & QCAD: status={g['watchdog_status']}, coupling={g['dynamic_coupling']}, drift_suppression={g['drift_suppression']}, token_overwrite_energy={g['token_overwrite_energy']}

    Deduce without repeating phrases across fields or introducing outside examples.

    Return strictly valid JSON:
    {{
      "modern_resolution": "deduction of why UGPE, LDOW, and the 5 spatial + 1 temporal epochs produced SHI, TTI, and Delta and how {pp['name']} counters {pv['name']} for {rag_packet['node']}",
      "protocol": "deduced execution steps using {pp['name']} and QCAD/UGPE/LDOW parameters to resolve {pv['name']}"
    }}
    """
    completion = nim_client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "Deduce all reasoning strictly from the provided mathematical and historical parameters. Do not use examples. Output JSON only."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.25,
        max_tokens=1100
    )
    return clean_and_parse_json(completion.choices[0].message.content or "")


def run_end_user_narratives(nim_client, node, calculated_metrics):
    pv = calculated_metrics["mapped_bottlenecks_obj"][0]
    pp = calculated_metrics["mapped_protocols_obj"][0]
    g = calculated_metrics["guardrails"]
    u = calculated_metrics["ugpe_ldow"]
    eb = calculated_metrics["epoch_bundle"]

    prompt = f"""
    Subject: "{node}"
    Deep sweep: 528 AD - 2026 AD | Mirror window: 586 AD - 1990 AD | Era: {pv['historical_era']} (year {calculated_metrics['era_year']})
    5 spatial epochs: {eb['spatial_epochs']} | 1 temporal epoch: {eb['temporal_epoch']}
    Friction vector: {pv['name']} ({pv['domain']}, freq={pv['frequency']})
    Stabilizing protocol: {pp['name']} ({pp['domain']}, chorus={pp['chorus']}, freq={pp['frequency']})
    UGPE/LDOW: ugpe_vector={u['ugpe_vector']}, ldow_ratio={u['ldow_ratio']}, ratio={calculated_metrics['stoichiometric_ratio']}, entropy={calculated_metrics['node_entropy_index']}
    Metrics: SHI={calculated_metrics['modern_uesp']['shi']}, TTI={calculated_metrics['modern_uesp']['tti']}, Delta={calculated_metrics['modern_uesp']['delta']}
    QCAD: coupling={g['dynamic_coupling']}, drift_suppression={g['drift_suppression']}

    Deduce three non-overlapping paragraphs strictly from these values without examples:
    {{
      "subject_overview": "why the UGPE, LDOW, and 5 spatial + 1 temporal epoch calculations yield SHI, TTI, and Delta for {node} under {pv['name']}",
      "historical_and_modern_contrast": "how the {calculated_metrics['era_year']} AD sweep position and historical resolution relate to {pp['name']} and its theoretical vs. empirical standing",
      "action_protocol": "protocol steps deduced from {pp['name']} and the QCAD/UGPE/LDOW values for {node}"
    }}
    """

    for model_id in NARRATIVE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "Deduce three distinct, eloquent paragraphs strictly from the supplied metrics and sweep era. Do not use examples. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.25,
                max_tokens=1100
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            if parsed:
                return [parsed]
        except Exception as err:
            print(f"[WARN] Narrative NIM model ({model_id}): {str(err)}")
    return []


def synthesize_detailed_report(node, session_id, calculated_metrics, epoch_data, rag_results, narratives, bio_quantum_data=None):
    modern = calculated_metrics["modern_uesp"]
    meanings = calculated_metrics["qualitative_meanings"]
    pv = calculated_metrics["mapped_bottlenecks_obj"][0]
    pp = calculated_metrics["mapped_protocols_obj"][0]
    parallel_event = pv["historical_era"]
    demon_name = pv["name"]
    angel_name = pp["name"]
    anchor = select_dynamic_prophetic_anchor(node, modern["tti"], modern["shi"], modern["delta"])

    best_parallel = parallel_event

    raw_era_res = epoch_data.get("era_resolution", "") if isinstance(epoch_data, dict) else ""
    raw_modern_res = epoch_data.get("modern_resolution", "") if isinstance(epoch_data, dict) else ""
    raw_protocol = ""

    for item in rag_results:
        if not isinstance(item, dict):
            continue
        if isinstance(item.get("modern_resolution"), str) and len(item["modern_resolution"]) > len(raw_modern_res):
            raw_modern_res = item["modern_resolution"]
        if isinstance(item.get("protocol"), str) and len(item["protocol"]) > len(raw_protocol):
            raw_protocol = item["protocol"]

    extra_paragraphs = []
    if isinstance(bio_quantum_data, dict) and isinstance(bio_quantum_data.get("structural_synthesis"), str) and bio_quantum_data["structural_synthesis"].strip():
        extra_paragraphs.append(sanitize_prose(bio_quantum_data["structural_synthesis"]))

    for n_item in narratives:
        if not isinstance(n_item, dict):
            continue
        for key in ("subject_overview", "historical_and_modern_contrast", "action_protocol"):
            val = n_item.get(key)
            if isinstance(val, str) and val.strip():
                extra_paragraphs.append(sanitize_prose(val))

    best_era_res = sanitize_prose(raw_era_res) or meanings["old_resolution"]
    best_modern_res = sanitize_prose(raw_modern_res) or meanings["resolution_map"]

    cleaned_protocol = sanitize_prose(raw_protocol)
    npftbc = calculated_metrics["sweep_npftbc"]
    protocol_intro = (
        f"Execute {angel_name} ({pp['domain']}) against {demon_name} ({pv['domain']}) for {node} "
        f"[TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}] "
        f"using deep-sweep N={npftbc['N']}, P={npftbc['P']}, F={npftbc['F']}, T={npftbc['T']} "
        f"(occupations={npftbc['timeline_occupations_count']}), B={npftbc['B']}, C={npftbc['C']}, "
        f"UGPE ({calculated_metrics['ugpe_ldow']['ugpe_vector']}), LDOW ({calculated_metrics['ugpe_ldow']['ldow_ratio']}), "
        f"5 spatial epochs {calculated_metrics['epoch_bundle']['spatial_epochs']}, temporal epoch {calculated_metrics['epoch_bundle']['temporal_epoch']}, "
        f"and QCAD coupling ({calculated_metrics['guardrails']['dynamic_coupling']}) across 528 AD - 2026 AD."
    )
    final_protocol = cleaned_protocol or protocol_intro
    if extra_paragraphs:
        final_protocol = final_protocol + "\n\n" + "\n\n".join(extra_paragraphs[:3])

    clean_context = sanitize_prose(
        f"{anchor['reference']}: \"{anchor['text']}\" — aligns {angel_name} with {demon_name} for {node} "
        f"(TTI={modern['tti']}, SHI={modern['shi']}, Delta={modern['delta']}) at {calculated_metrics['era_year']} AD."
    )

    return {
        "node": node,
        "tti": modern["tti"],
        "shi": modern["shi"],
        "delta": modern["delta"],
        "sweep_npftbc": npftbc,
        "historical_parallel": best_parallel,
        "era_resolution": best_era_res,
        "modern_resolution": best_modern_res,
        "biblical_tie": {
            "verse": anchor["reference"],
            "context": clean_context
        },
        "protocol": final_protocol,
        "session_id": session_id
    }


async def _run_pipeline_async(node, session_id, bottlenecks_count, protocols_count):
    cache_key = hashlib.sha256(f"{node}|{bottlenecks_count}|{protocols_count}".encode("utf-8")).hexdigest()
    cached_base = _RESPONSE_CACHE.get(cache_key)

    loop = asyncio.get_running_loop()
    nim_client = get_nim_client()

    if cached_base:
        calculated_metrics = cached_base["calculated_metrics"]
        rag_packet = build_rag_context_packet(node, session_id, calculated_metrics)
        epoch_data = cached_base["epoch_data"]
        rag_results = cached_base["rag_results"]
        narratives = cached_base["narratives"]
        bio_quantum_data = cached_base["bio_quantum_data"]
    else:
        calculated_metrics = await loop.run_in_executor(
            _EXECUTOR,
            lambda: execute_chronos_timeline_sweep(node, bottlenecks_count, protocols_count, nim_client=nim_client)
        )
        rag_packet = build_rag_context_packet(node, session_id, calculated_metrics)

        epoch_future = loop.run_in_executor(
            _EXECUTOR,
            lambda: run_epoch_analysis(nim_client, node, calculated_metrics, rag_packet)
        )
        bio_quantum_future = loop.run_in_executor(
            _EXECUTOR,
            lambda: run_bio_quantum_analysis(nim_client, node, calculated_metrics, rag_packet)
        )
        rag_futures = [
            loop.run_in_executor(
                _EXECUTOR,
                lambda m=NARRATIVE_NIM_MODELS[idx % len(NARRATIVE_NIM_MODELS)], l=lens_name, d=lens_directive: query_rag_instance(
                    nim_client, m, l, d, rag_packet
                )
            )
            for idx, (lens_name, lens_directive) in enumerate(RAG_LENSES)
        ]
        narrative_future = loop.run_in_executor(
            _EXECUTOR,
            lambda: run_end_user_narratives(nim_client, node, calculated_metrics)
        )

        epoch_data = await epoch_future
        bio_quantum_data = await bio_quantum_future
        raw_rag = await asyncio.gather(*rag_futures, return_exceptions=True)
        rag_results = []
        for idx, item in enumerate(raw_rag):
            if isinstance(item, Exception):
                lens_name = RAG_LENSES[idx][0]
                print(f"[WARN] RAG instance ({lens_name}): {str(item)}")
            elif item:
                rag_results.append(item)

        raw_narratives = await narrative_future
        narratives = raw_narratives if isinstance(raw_narratives, list) else []

        _RESPONSE_CACHE[cache_key] = {
            "calculated_metrics": calculated_metrics,
            "epoch_data": epoch_data,
            "rag_results": rag_results,
            "narratives": narratives,
            "bio_quantum_data": bio_quantum_data
        }

    audit_data = synthesize_detailed_report(
        node, session_id, calculated_metrics, epoch_data, rag_results, narratives, bio_quantum_data=bio_quantum_data
    )
    audit_data["timestamp"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return audit_data


def execute_scan():
    node = os.getenv("TARGET_NODE", "Global Infrastructure")
    session_id = os.getenv("SESSION_ID", "manual_test")
    bottlenecks_count = int(os.getenv("BOTTLENECK_COUNT", "7"))
    protocols_count = int(os.getenv("PROTOCOL_COUNT", "12"))

    try:
        audit_data = asyncio.run(
            _run_pipeline_async(node, session_id, bottlenecks_count, protocols_count)
        )

        os.makedirs("data", exist_ok=True)
        with open(f"data/session_{session_id}.json", "w") as f:
            json.dump(audit_data, f)
        with open("data/resonance_output.json", "w") as f:
            json.dump(audit_data, f)

        print(f"SUCCESS: Audit saved for session {session_id}")

    except Exception as e:
        print(f"ERROR: {str(e)}")


if __name__ == "__main__":
    execute_scan()
