from marshmallow import Schema, fields, validate


class FiltersSchema(Schema):
    programme = fields.String(metadata={"description": "Exact degree programme name"})
    language = fields.String(metadata={"description": "Language of instruction, e.g. English"})
    term = fields.String(metadata={"description": "Autumn, Spring or Summer"})
    min_credits = fields.Float(validate=validate.Range(min=0, max=300))
    max_credits = fields.Float(validate=validate.Range(min=0, max=300))


class AskSchema(Schema):
    question = fields.String(required=True, validate=validate.Length(min=1, max=500),
                             metadata={"example": "Which courses teach machine learning?"})
    filters = fields.Nested(FiltersSchema, load_default=dict)
    context_code = fields.String(
        load_default=None, validate=validate.Length(max=32),
        metadata={"description": "Course the previous turn was about, for follow-up questions"})


class AnswerItemSchema(Schema):
    code = fields.String()
    name = fields.String()
    credits = fields.Float()
    text = fields.String(metadata={"description": "Sentence copied from the course description"})
    section = fields.String()
    url = fields.String(metadata={"description": "Source page of the course"})
    source = fields.String(metadata={"description": "'sample' for invented example data, else 'scraped'"})


class LLMSchema(Schema):
    ok = fields.Boolean()
    text = fields.String()
    cited = fields.List(fields.String())
    model = fields.String()


class AnswerSchema(Schema):
    question = fields.String()
    lang = fields.String(metadata={"description": "Detected language of the question: en or fi"})
    intent = fields.String()
    status = fields.String(metadata={"description": "answered or refused"})
    confidence = fields.Float()
    badge = fields.String(metadata={"description": "high, medium or low"})
    reason = fields.String(metadata={"description": "Why it was refused, if it was"})
    items = fields.List(fields.Nested(AnswerItemSchema))
    prerequisites = fields.List(fields.Dict())
    signals = fields.Dict(metadata={"description": "The numbers behind the confidence score"})
    llm = fields.Nested(LLMSchema, allow_none=True,
                        metadata={"description": "Checked AI wording, only when an LLM key is configured"})
    contact_url = fields.String(metadata={"description": "Where to ask a human"})


class CourseQuerySchema(FiltersSchema):
    q = fields.String(validate=validate.Length(max=200),
                      metadata={"description": "Optional search text; results are then ranked"})


class CourseSchema(Schema):
    code = fields.String()
    name = fields.String()
    credits = fields.Float()
    programme = fields.String()
    language = fields.String()
    term = fields.String()
    objectives = fields.String()
    content = fields.String()
    prerequisites_text = fields.String()
    prerequisite_codes = fields.List(fields.String())
    assessment = fields.String()
    url = fields.String()
    source = fields.String()
    last_checked = fields.String()


class CourseDetailSchema(CourseSchema):
    building_on = fields.List(fields.String(), metadata={"description": "Codes of courses that need this one"})
    prerequisites_in_data = fields.Dict(keys=fields.String(), values=fields.Boolean())


class PlanRequestSchema(Schema):
    interests = fields.String(required=True, validate=validate.Length(min=1, max=300))
    term = fields.String(required=True)
    completed = fields.List(fields.String(validate=validate.Length(max=32)), load_default=list,
                            validate=validate.Length(max=100))


class PrereqCheckSchema(Schema):
    code = fields.String(allow_none=True)
    name = fields.String(allow_none=True)
    status = fields.String(metadata={"description": "met, missing or unverifiable"})
    note = fields.String()


class PlannedCourseSchema(Schema):
    code = fields.String()
    name = fields.String()
    credits = fields.Float()
    term = fields.String()
    reason = fields.String()
    checks = fields.List(fields.Nested(PrereqCheckSchema))


class PlanSchema(Schema):
    interests = fields.String()
    term = fields.String()
    completed = fields.List(fields.String())
    courses = fields.List(fields.Nested(PlannedCourseSchema))
    total_credits = fields.Float()
    notes = fields.List(fields.String())


class HealthSchema(Schema):
    status = fields.String()
    courses = fields.Integer()
    data = fields.String(metadata={"description": "sample, scraped, mixed or none"})
    embeddings = fields.Boolean()
    llm = fields.Boolean()
