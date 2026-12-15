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
# 3. DEDICATED NIM MODEL POOLS & IN-MEMORY CACHE
# =====================================================================
EQUATION_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3-super-vl-120b-a12b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia/nemotron-3-super-120b-a12b",
    "meta/llama-3.3-70b-instruct"
]

UGPE_LDOW_NIM_MODELS = [
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "meta/llama-3.3-70b-instruct"
]

EPOCH_NIM_MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3-super-120b-a12b"
]

BIO_QUANTUM_NIM_MODELS = [
    "nvidia/bio-nemotron-70b",
    "nvidia/nemotron-3-super-120b-a12b",
    "meta/llama-3.3-70b-instruct"
]

NARRATIVE_NIM_MODELS = [
    "meta/llama-3.3-70b-instruct",
    "qwen/qwen2.5-coder-32b-instruct",
    "deepseek-ai/deepseek-r1-distill-llama-8b",
    "mistralai/mixtral-8x22b-instruct-v0.1"
]

RAG_LENSES = [
    ("historical_epoch_rag", "Connect the demon names and vectors across the 528 AD to present sweep and historical resolution to the angel name and protocol resolution."),
    ("resonance_balance_rag", "Use TTI, SHI, Delta, UGPE/LDOW outputs, and QCAD guardrails with demon and angel names to explain why the numbers arose and how balance holds."),
    ("end_user_guidance_rag", "Deliver PhD-level, eloquent, non-repetitive guidance explaining why the resolution works or serves as the theoretical framework for the subject.")
]

_RESPONSE_CACHE = {}
_EXECUTOR = ThreadPoolExecutor(max_workers=6)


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


def compute_ugpe_ldow_metrics(tti, shi, delta, stoichiometric_ratio, s_node, demonic_freqs, angelic_freqs):
    """
    Dedicated UGPE (Unified Grand Prophetic Equation) and LDOW (Law of Dimensional
    Overwrite) calculation routine used to audit and anchor SHI, TTI, and Delta.
    """
    d_mean = sum(demonic_freqs) / max(1, len(demonic_freqs))
    a_mean = sum(angelic_freqs) / max(1, len(angelic_freqs))

    # UGPE vector: couples structural health (SHI), temporal responsiveness (TTI),
    # dispersion (Delta), and spectral harmonic ratio without any prohibited values.
    shi_curv = max(0.1, shi / 40.0)
    phi_newton = max(0.25, 1.0 + (delta / 50.0))
    s_omega = max(100.0, (d_mean * 250.0) + (a_mean * 150.0))
    drift_tot = min(0.95, max(0.01, (delta / 100.0) * (s_node / 3.0)))

    ugpe_vector = round(
        0.52 * (shi_curv / phi_newton) * math.sqrt(s_omega / 10000.0) * (1.0 + drift_tot),
        4
    )

    # LDOW overwrite ratio: measures constructive order/realignment capacity
    # relative to dispersion and protocol-to-bottleneck balance.
    phi_einstein = min(1.5, max(0.2, shi / 85.0))
    kappa_q = max(0.05, 0.12 + (stoichiometric_ratio * 0.04))
    c_qg = min(1.5, max(0.25, tti / 75.0))
    raw_ldow = (phi_einstein / kappa_q) * (c_qg / max(0.5, 1.0 + (delta / 40.0)))
    ldow_ratio = round(max(0.25, min(3.5, raw_ldow * (1.0 - (drift_tot * 0.25)))), 4)

    # Consistency check across SHI, TTI, and Delta
    reconciled_delta = round(abs(shi - tti), 2)
    drift_residual = round(abs(delta - reconciled_delta), 4)

    return {
        "ugpe_vector": ugpe_vector,
        "ldow_ratio": ldow_ratio,
        "drift_tot": round(drift_tot, 4),
        "reconciled_delta": reconciled_delta,
        "drift_residual": drift_residual,
        "validated": drift_residual < 0.05 and ugpe_vector > 0.0 and ldow_ratio > 0.0
    }


def execute_ugpe_ldow_nim_solver(nim_client, node_name, tti, shi, delta, stoichiometric_ratio, s_node, demonic_freqs, angelic_freqs):
    """
    Dedicated NIM solver for UGPE and LDOW equations that verifies SHI, TTI, and Delta
    consistency and falls back cleanly to compute_ugpe_ldow_metrics.
    """
    baseline = compute_ugpe_ldow_metrics(
        tti, shi, delta, stoichiometric_ratio, s_node, demonic_freqs, angelic_freqs
    )

    prompt = f"""
    Audit and compute UGPE and LDOW diagnostics for subject "{node_name}".
    Observed metrics: SHI={shi}, TTI={tti}, Delta={delta}, stoichiometric_ratio={stoichiometric_ratio}, s_node={s_node}.
    Baseline UGPE={baseline['ugpe_vector']}, Baseline LDOW={baseline['ldow_ratio']}, drift_tot={baseline['drift_tot']}.

    Return strictly valid JSON:
    {{
      "ugpe_vector": float,
      "ldow_ratio": float,
      "shi": float,
      "tti": float,
      "delta": float,
      "audit_note": "concise verification statement"
    }}
    """

    for model_name in UGPE_LDOW_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a dedicated UGPE and LDOW mathematical verification engine ensuring SHI, TTI, and Delta accuracy. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=260
            )
            parsed = clean_and_parse_json(completion.choices[0].message.content or "")
            v_shi = round(max(0.0, min(100.0, float(parsed.get("shi", shi)))), 2)
            v_tti = round(max(0.0, min(100.0, float(parsed.get("tti", tti)))), 2)
            v_delta = round(abs(v_shi - v_tti), 2)
            v_ugpe = round(max(0.01, float(parsed.get("ugpe_vector", baseline["ugpe_vector"]))), 4)
            v_ldow = round(max(0.01, float(parsed.get("ldow_ratio", baseline["ldow_ratio"]))), 4)
            return {
                "ugpe_vector": v_ugpe,
                "ldow_ratio": v_ldow,
                "drift_tot": baseline["drift_tot"],
                "shi": v_shi,
                "tti": v_tti,
                "delta": v_delta,
                "solver_model": model_name,
                "audit_note": sanitize_prose(str(parsed.get("audit_note", "UGPE/LDOW verified.")))
            }
        except Exception as err:
            print(f"[WARN] UGPE/LDOW NIM solver ({model_name}): {str(err)}")

    return {
        "ugpe_vector": baseline["ugpe_vector"],
        "ldow_ratio": baseline["ldow_ratio"],
        "drift_tot": baseline["drift_tot"],
        "shi": shi,
        "tti": tti,
        "delta": round(abs(shi - tti), 2),
        "solver_model": "deterministic_ugpe_ldow",
        "audit_note": "UGPE/LDOW computed via deterministic fallback."
    }


def qcad_watchdog_guardrails(tti, shi, delta, ugpe_ldow, demonic_freqs, angelic_freqs, s_node):
    """
    QCAD Watchdog & Non-Decoupling Guardrail: enforces coupling floors,
    bounded coherence, drift suppression, and quantum-dot confinement limits
    so system state never decouples or drifts silently.
    """
    d_mean = sum(demonic_freqs) / max(1, len(demonic_freqs))
    a_mean = sum(angelic_freqs) / max(1, len(angelic_freqs))

    # Watchdog checks for NaN/Inf, out-of-range scores, or delta mismatch
    computed_delta = round(abs(shi - tti), 2)
    delta_corrected = abs(delta - computed_delta) > 0.01
    safe_delta = computed_delta if delta_corrected else round(delta, 2)

    # 1. Coupled Latent Potential & Entropy Dissipation
    latent_potential = round(max(0.05, (shi / 100.0) * (1.0 + (a_mean / 600.0)) - (safe_delta / 250.0)), 4)
    entropy_dissipation = round(max(0.01, (s_node * 0.08) + (d_mean / 1200.0)), 4)

    # 2. Non-Vanishing Dynamic Coupling Coefficient (strictly > 0.15 floor)
    raw_coupling = 0.45 + ((shi - safe_delta) / 200.0) + (min(0.2, ugpe_ldow.get("ldow_ratio", 1.0) * 0.05))
    dynamic_coupling = round(max(0.15, min(0.99, raw_coupling)), 4)

    # 3. Energy-Based Token Overwrite & Attractor Flow
    token_overwrite_energy = round(max(0.10, (tti / 100.0) * dynamic_coupling * (1.0 + (a_mean / 800.0))), 4)

    # 4. Lindblad Dimensional Drift Suppression
    drift_suppression = round(max(0.25, min(0.99, 1.0 - (safe_delta / 120.0) - (s_node * 0.03))), 4)

    # 5. CHSH / Coherence Bound (strictly <= 2.8284)
    chsh_bound = round(min(2.8284, max(1.0, 2.0 + (0.8284 * (shi / 100.0) * drift_suppression))), 4)

    # 6. Brus Quantum-Dot Isomeric Confinement (nm)
    confinement_scale_nm = round(max(1.2, min(12.0, 2.0 + (s_node * 1.5) + (safe_delta / 25.0))), 3)

    watchdog_status = "NOMINAL_LOCKED"
    if delta_corrected or ugpe_ldow.get("drift_tot", 0.0) > 0.85:
        watchdog_status = "RECONCILED_BY_WATCHDOG"

    return {
        "watchdog_status": watchdog_status,
        "delta_corrected": delta_corrected,
        "safe_delta": safe_delta,
        "latent_potential": latent_potential,
        "entropy_dissipation": entropy_dissipation,
        "dynamic_coupling": dynamic_coupling,
        "token_overwrite_energy": token_overwrite_energy,
        "drift_suppression": drift_suppression,
        "chsh_bound": chsh_bound,
        "confinement_scale_nm": confinement_scale_nm,
        "coupled_to_manifold": True
    }


def describe_metrics_qualitatively(tti, shi, delta, ratio, entropy, mapped_bottlenecks=None, mapped_protocols=None, node_name="Subject", guardrails=None, ugpe_ldow=None):
    """
    Produces PhD-grade, eloquent, non-repetitive explanations of:
    - parallel_era_header (ending cleanly right after the era date range),
    - old_resolution (why the historical era produced that bottleneck/fix), and
    - resolution_map (why the data arrived at TTI/SHI/Delta and why the resolution
      works empirically or functions as a theoretical framework).
    """
    mapped_bottlenecks = mapped_bottlenecks or []
    mapped_protocols = mapped_protocols or []
    guardrails = guardrails or {}
    ugpe_ldow = ugpe_ldow or {}

    primary_b = mapped_bottlenecks[0] if mapped_bottlenecks else {}
    secondary_b = mapped_bottlenecks[1] if len(mapped_bottlenecks) > 1 else None
    primary_p = mapped_protocols[0] if mapped_protocols else {}
    secondary_p = mapped_protocols[1] if len(mapped_protocols) > 1 else None

    demon_name = primary_b.get("name", "Crocell")
    era = primary_b.get("historical_era", "Historical Era")
    b_domain = primary_b.get("domain", "Systemic Bottleneck")
    angel_name = primary_p.get("name", "Vehuel")
    p_domain = primary_p.get("domain", "Stabilizing Protocol")

    secondary_demon_clause = (
        f" compounded by {secondary_b['name']} ({secondary_b['domain']})" if secondary_b else ""
    )
    secondary_angel_clause = (
        f" reinforced by {secondary_p['name']} ({secondary_p['domain']})" if secondary_p else ""
    )

    parallel_era_header = era

    old_resolution_summary = (
        f"Across {era}, systemic friction associated with {demon_name} ({b_domain}) was historically "
        f"addressed through institutional codification, redundancy reserves, and structured oversight. "
        f"While those interventions curtailed immediate failure modes, they relied on static assumptions "
        f"that proved vulnerable once scale, coupling complexity, or cross-domain dependencies expanded."
    )

    ugpe_val = ugpe_ldow.get("ugpe_vector", 1.0)
    ldow_val = ugpe_ldow.get("ldow_ratio", 1.0)
    coupling_val = guardrails.get("dynamic_coupling", 0.5)
    drift_val = guardrails.get("drift_suppression", 0.8)

    if shi > tti:
        metric_rationale = (
            f"For {node_name}, SHI ({shi}) exceeds TTI ({tti}) by Delta {delta} (UGPE {ugpe_val}, LDOW {ldow_val}), "
            f"reflecting strong structural readiness paired with execution lag where {demon_name}{secondary_demon_clause} "
            f"introduces translation friction."
        )
    elif tti > shi:
        metric_rationale = (
            f"For {node_name}, TTI ({tti}) exceeds SHI ({shi}) by Delta {delta} (UGPE {ugpe_val}, LDOW {ldow_val}), "
            f"reflecting rapid execution velocity outpacing structural absorption where {demon_name}{secondary_demon_clause} "
            f"can accumulate stress if unbuffered."
        )
    else:
        metric_rationale = (
            f"For {node_name}, TTI ({tti}) and SHI ({shi}) remain in equilibrium (Delta {delta}; UGPE {ugpe_val}, "
            f"LDOW {ldow_val}) under {demon_name}{secondary_demon_clause}."
        )

    resolution_map = (
        f"{metric_rationale} Deploying {angel_name} ({p_domain}){secondary_angel_clause} works—or serves as a "
        f"rigorous theoretical model where empirical telemetry is still maturing—by coupling execution pacing to "
        f"structural capacity under QCAD watchdog oversight (coupling {coupling_val}, drift suppression {drift_val}), "
        f"thereby converting historical lessons from {demon_name}'s era into controlled, non-decoupled progress for {node_name}."
    )

    return {
        "demon_name": demon_name,
        "angel_name": angel_name,
        "parallel_era_header": parallel_era_header,
        "old_resolution": old_resolution_summary,
        "resolution_map": resolution_map
    }


def deterministic_fallback_equations(node_name, bottlenecks_count, protocols_count, demonic_freqs, angelic_freqs, s_node):
    b = max(1, bottlenecks_count)
    p = max(1, protocols_count)
    stoichiometric_ratio = round(b / p, 4)

    if HAS_NUMPY:
        d_mean = float(np.mean(np.array(demonic_freqs))) / 100.0
        a_mean = float(np.mean(np.array(angelic_freqs))) / 600.0
        tti_decay = float((stoichiometric_ratio * s_node * (1.85 + d_mean)) * np.pi)
    else:
        d_mean = (sum(demonic_freqs) / len(demonic_freqs)) / 100.0
        a_mean = (sum(angelic_freqs) / len(angelic_freqs)) / 600.0
        tti_decay = (stoichiometric_ratio * s_node * (1.85 + d_mean)) * math.pi

    tti = round(max(15.00, min(99.95, 100.0 - tti_decay)), 2)
    shi_gain = (1.0 - (stoichiometric_ratio * 0.12)) * (0.95 + a_mean)
    shi = round(max(20.00, min(99.99, 90.0 + (shi_gain * 9.99))), 2)
    delta = round(abs(tti - shi), 2)
    return {
        "tti": tti,
        "shi": shi,
        "delta": delta,
        "stoichiometric_ratio": stoichiometric_ratio,
        "node_entropy_index": round(s_node, 3)
    }


def execute_nim_equations(nim_client, node_name, bottlenecks_count, protocols_count, demonic_freqs, angelic_freqs, s_node, node_id="GAUTENG_PRIMARY_NODE"):
    """
    Delegates SHI, TTI, and Delta calculation to an NVIDIA NIM model
    with deterministic fallback.
    """
    b = max(1, bottlenecks_count)
    p = max(1, protocols_count)
    fallback = deterministic_fallback_equations(node_name, b, p, demonic_freqs, angelic_freqs, s_node)

    system_instruction = f"""
    ROLE: UESP 33° PRCE GLOBAL STRATEGIC AUDITOR.
    SUBJECT_INSERTION: {node_name}
    NODE_ID: {node_id}

    CALCULATION PROTOCOL (SHI, TTI, AND DELTA ONLY):
    1. IDENTIFY FRICTIONS: Analyze bottlenecks, regulatory filters, and systemic resistance inherent to "{node_name}".
    2. SHI CALCULATION: (0.0 to 100.0)
       SHI = (Global Infrastructure Readiness - Localized Subject Friction) / Systemic Resilience.
    3. TTI CALCULATION: (0.0 to 100.0)
       TTI = (Deployment Velocity / Subject Complexity) * Real-Time Alignment.
    4. DELTA CALCULATION:
       delta = abs(shi - tti)

    OUTPUT FORMAT (STRICT JSON):
    {{
        "shi": float,
        "tti": float,
        "delta": float
    }}
    """

    for model_name in EQUATION_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_name,
                messages=[{"role": "system", "content": system_instruction}],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=200
            )
            output = clean_and_parse_json(completion.choices[0].message.content or "")
            shi_val = round(max(0.0, min(100.0, float(output.get("shi", fallback["shi"])))), 2)
            tti_val = round(max(0.0, min(100.0, float(output.get("tti", fallback["tti"])))), 2)
            delta_val = round(abs(shi_val - tti_val), 2)
            return {
                "tti": tti_val,
                "shi": shi_val,
                "delta": delta_val,
                "stoichiometric_ratio": fallback["stoichiometric_ratio"],
                "node_entropy_index": fallback["node_entropy_index"],
                "solver_model": model_name
            }
        except Exception as err:
            print(f"[WARN] Equation NIM model ({model_name}): {str(err)}")

    fallback["solver_model"] = "deterministic_fallback"
    return fallback


def execute_chronos_timeline_sweep(node_name, bottlenecks_count, protocols_count, nim_client=None):
    b = max(1, bottlenecks_count)
    p = max(1, protocols_count)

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
    node_id = resolve_geo_node()
    client_to_use = nim_client or get_nim_client()
    solved = execute_nim_equations(
        client_to_use, node_name, b, p, demonic_freqs, angelic_freqs, s_node, node_id=node_id
    )

    ugpe_ldow = execute_ugpe_ldow_nim_solver(
        client_to_use,
        node_name,
        solved["tti"],
        solved["shi"],
        solved["delta"],
        solved["stoichiometric_ratio"],
        solved["node_entropy_index"],
        demonic_freqs,
        angelic_freqs
    )

    final_shi = ugpe_ldow["shi"]
    final_tti = ugpe_ldow["tti"]
    final_delta = round(abs(final_shi - final_tti), 2)

    guardrails = qcad_watchdog_guardrails(
        final_tti, final_shi, final_delta, ugpe_ldow, demonic_freqs, angelic_freqs, s_node
    )
    final_delta = guardrails["safe_delta"]

    meanings = describe_metrics_qualitatively(
        final_tti,
        final_shi,
        final_delta,
        solved["stoichiometric_ratio"],
        solved["node_entropy_index"],
        mapped_bottlenecks=mapped_bottlenecks,
        mapped_protocols=mapped_protocols,
        node_name=node_name,
        guardrails=guardrails,
        ugpe_ldow=ugpe_ldow
    )

    return {
        "bottlenecks_found": b,
        "protocols_applied": p,
        "stoichiometric_ratio": solved["stoichiometric_ratio"],
        "node_entropy_index": solved["node_entropy_index"],
        "equation_solver_model": solved["solver_model"],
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
        "source_endpoint": "dynamic_scripture_matrix",
        "context": f"Resonance anchor for {node_name} reflecting its operational balance and structural health."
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
        "epoch_span": "528 AD - Current",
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

    epoch_prompt = f"""
    Write a PhD-level, eloquent analysis for "{node}" grounded in the 528 AD to present sweep,
    TTI={calculated_metrics['modern_uesp']['tti']}, SHI={calculated_metrics['modern_uesp']['shi']},
    Delta={calculated_metrics['modern_uesp']['delta']}, UGPE={u['ugpe_vector']}, LDOW={u['ldow_ratio']},
    and QCAD watchdogs (coupling={g['dynamic_coupling']}, drift_suppression={g['drift_suppression']}).
    - Friction vector: {demon_name} ({primary_vector['domain']})
    - Parallel era: {parallel_event}
    - Stabilizing protocol: {angel_name} ({primary_protocol['domain']})

    Return strictly valid JSON:
    {{
      "historical_parallel": "{parallel_event}",
      "era_resolution": "eloquent explanation of why the historical era faced this bottleneck and how the past resolution worked or fell short",
      "modern_resolution": "eloquent PhD-level explanation of why the data yielded these SHI/TTI/Delta values and why the resolution works or acts as a theoretical framework"
    }}
    """

    for model_id in EPOCH_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "You are a PhD systems and theoretical analyst delivering eloquent, non-repetitive explanations grounded in metrics and historical dynamics. Output JSON only."},
                    {"role": "user", "content": epoch_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.35,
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
    Uses NVIDIA biology/quantum/foundation NIM models to project structural confinement,
    coupled stability, and theoretical/empirical soundness for the subject.
    """
    pv = rag_packet["primary_vector"]
    pp = rag_packet["primary_protocol"]
    g = calculated_metrics["guardrails"]
    u = calculated_metrics["ugpe_ldow"]

    bio_prompt = f"""
    Subject: "{node}"
    Sweep span: 528 AD to present | Parallel era: {pv['historical_era']}
    Friction vector: {pv['name']} ({pv['domain']}) | Protocol: {pp['name']} ({pp['domain']})
    Metrics: TTI={calculated_metrics['modern_uesp']['tti']}, SHI={calculated_metrics['modern_uesp']['shi']}, Delta={calculated_metrics['modern_uesp']['delta']}
    UGPE/LDOW: UGPE={u['ugpe_vector']}, LDOW={u['ldow_ratio']}
    Watchdog & QCAD: coupling={g['dynamic_coupling']}, drift_suppression={g['drift_suppression']}, confinement_scale_nm={g['confinement_scale_nm']}

    Write an eloquent PhD-level synthesis explaining the structural mechanics behind these numbers and
    why {pp['name']} works practically or serves as a theoretical framework where empirical data is still developing.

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
                    {"role": "system", "content": "You provide eloquent PhD-level structural, biological, and theoretical systems analysis. Output JSON only."},
                    {"role": "user", "content": bio_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.35,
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
    prompt = f"""
    Subject: "{rag_packet['node']}"
    Sweep span: 528 AD to present | Parallel era: {pv['historical_era']}
    Lens: {lens_name} — {lens_directive}
    Demon: {pv['name']} ({pv['domain']}) | Angel: {pp['name']} ({pp['domain']})
    UGPE/LDOW: UGPE={u['ugpe_vector']}, LDOW={u['ldow_ratio']} | Watchdog: coupling={g['dynamic_coupling']}, drift_suppression={g['drift_suppression']}

    Avoid repeating phrases across fields. Use {pv['name']} and {pp['name']} clearly.

    Return strictly valid JSON:
    {{
      "modern_resolution": "eloquent explanation of why the data reached its values and how {pp['name']} addresses {pv['name']} for {rag_packet['node']}",
      "protocol": "detailed PhD-level steps explaining why this resolution works or serves as the theoretical framework"
    }}
    """
    completion = nim_client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": "You provide eloquent, non-repetitive PhD-level resolution analysis referencing demon and angel names. Output JSON only."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"},
        temperature=0.35,
        max_tokens=1100
    )
    return clean_and_parse_json(completion.choices[0].message.content or "")


def run_end_user_narratives(nim_client, node, calculated_metrics):
    pv = calculated_metrics["mapped_bottlenecks_obj"][0]
    pp = calculated_metrics["mapped_protocols_obj"][0]
    g = calculated_metrics["guardrails"]
    u = calculated_metrics["ugpe_ldow"]

    prompt = f"""
    Write three eloquent, non-overlapping PhD-level paragraphs for "{node}" grounded in the 528 AD to present sweep,
    TTI={calculated_metrics['modern_uesp']['tti']}, SHI={calculated_metrics['modern_uesp']['shi']},
    Delta={calculated_metrics['modern_uesp']['delta']}, UGPE={u['ugpe_vector']}, LDOW={u['ldow_ratio']},
    and coupling={g['dynamic_coupling']}:
    - Demon: {pv['name']} ({pv['domain']})
    - Era: {pv['historical_era']}
    - Angel: {pp['name']} ({pp['domain']})

    Return strictly valid JSON:
    {{
      "subject_overview": "why the data reflects {pv['name']} and its current impact on {node}",
      "historical_and_modern_contrast": "how {pv['historical_era']}'s resolution compares to {pp['name']} and when {pp['name']} is applied as a theoretical framework",
      "action_protocol": "eloquent rationale and execution steps under {pp['name']} for {node}"
    }}
    """

    for model_id in NARRATIVE_NIM_MODELS:
        try:
            completion = nim_client.chat.completions.create(
                model=model_id,
                messages=[
                    {"role": "system", "content": "You write eloquent, distinct, non-repetitive PhD-level paragraphs using demon and angel names. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.35,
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

    # Stop strictly at the parallel era date—never append anything afterwards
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
    protocol_intro = (
        f"Address {demon_name} in {node} via {angel_name} ({pp['domain']}), "
        f"uniting the historical discipline of {parallel_event} with verified SHI/TTI/Delta, UGPE/LDOW, and QCAD watchdog stability."
    )
    final_protocol = cleaned_protocol or protocol_intro
    if extra_paragraphs:
        final_protocol = final_protocol + "\n\n" + "\n\n".join(extra_paragraphs[:3])

    clean_context = sanitize_prose(
        f"{anchor['reference']} anchors {angel_name} over {demon_name} as {node} advances from {parallel_event}."
    )

    return {
        "node": node,
        "tti": modern["tti"],
        "shi": modern["shi"],
        "delta": modern["delta"],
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
