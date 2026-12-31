"""Rules shared by several endpoints for what people may send."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Email = Annotated[EmailStr, AfterValidator(str.lower)]
# Long, with no rules about symbols: current NIST and OWASP advice for a password used alone.
NewPassword = Annotated[str, Field(min_length=15, max_length=128)]


class Input(BaseModel):
    # Refuse unknown fields, so sending a "company_id" or "role" is an error and not ignored.
    model_config = ConfigDict(extra="forbid")


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)
