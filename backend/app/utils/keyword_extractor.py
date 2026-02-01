"""
Keyword Extractor Utility
Extracts relevant keywords from ticket text for skill matching.
"""

import re
from typing import Set, List


# Domain-specific keywords for IT helpdesk
IT_KEYWORDS = {
    # Infrastructure
    'network', 'server', 'database', 'cloud', 'hardware', 'software',
    'firewall', 'router', 'switch', 'dns', 'dhcp', 'vpn',
    
    # Security
    'security', 'password', 'access', 'authentication', 'authorization',
    'encryption', 'breach', 'vulnerability', 'malware', 'phishing',
    
    # Applications
    'application', 'api', 'integration', 'update', 'install', 'upgrade',
    'crash', 'error', 'bug', 'performance', 'slow', 'timeout',
    
    # Data
    'data', 'backup', 'restore', 'migration', 'analytics', 'report',
    
    # User issues
    'login', 'logout', 'account', 'profile', 'settings', 'permission',
    
    # Business
    'billing', 'payment', 'invoice', 'subscription', 'license',
    'crm', 'erp', 'saas'
}


def extract_keywords(text: str, custom_keywords: Set[str] = None) -> Set[str]:
    """
    Extract relevant keywords from text.
    
    Args:
        text: Input text to extract keywords from
        custom_keywords: Optional additional keywords to look for
        
    Returns:
        Set of matched keywords
    """
    keywords = IT_KEYWORDS.copy()
    if custom_keywords:
        keywords.update(custom_keywords)
    
    # Normalize and tokenize
    words = set(re.findall(r'\b[a-zA-Z]+\b', text.lower()))
    
    # Return intersection
    return words.intersection(keywords)


def extract_technical_terms(text: str) -> List[str]:
    """
    Extract technical terms and phrases from text.
    
    Args:
        text: Input text
        
    Returns:
        List of technical terms found
    """
    # Common technical patterns
    patterns = [
        r'\b[A-Z]{2,}(?:\s+[A-Z]{2,})*\b',  # Acronyms like SQL, API
        r'\b\w+(?:\.\d+)+\b',  # Version numbers like 2.0.1
        r'\b\w+\s+(?:server|service|system|platform)\b',  # Service names
    ]
    
    terms = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        terms.extend(matches)
    
    return list(set(terms))


def get_keyword_score(text: str, skill_names: Set[str]) -> float:
    """
    Calculate keyword match score between text and skills.
    
    Args:
        text: Input text
        skill_names: Set of skill names to match against
        
    Returns:
        Score between 0 and 1
    """
    extracted = extract_keywords(text)
    skill_names_lower = {s.lower() for s in skill_names}
    
    if not skill_names_lower:
        return 0.0
    
    matched = extracted.intersection(skill_names_lower)
    return len(matched) / len(skill_names_lower)
