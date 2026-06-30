
from dataclasses import dataclass, field
from typing import Any, Optional, List

SOURCE_CSV = "csv"
SOURCE_GITHUB = "github"

METHOD_DIRECT = "direct"        
METHOD_API = "api"              
METHOD_INFERRED = "inferred"    
METHOD_REGEX = "regex"          
METHOD_SPLIT = "split"          

@dataclass
class RawField:

    value: Any
    source: str
    method: str
    confidence: float


@dataclass
class RawRecord:
   
    source_name: str 

    full_name: Optional[RawField] = None
    headline: Optional[RawField] = None
    location_raw: Optional[RawField] = None   
    years_experience: Optional[RawField] = None
    bio: Optional[RawField] = None

    github_url: Optional[RawField] = None
    linkedin_url: Optional[RawField] = None
    portfolio_url: Optional[RawField] = None

    emails: List[RawField] = field(default_factory=list)
    phones: List[RawField] = field(default_factory=list)
    skills_raw: List[RawField] = field(default_factory=list)
    experience: List[dict] = field(default_factory=list)
    education: List[dict] = field(default_factory=list)
