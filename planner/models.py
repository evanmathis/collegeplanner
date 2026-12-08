from collections import OrderedDict
from datetime import date, datetime

from . import db

SCHOOL_STATUSES = ["Considering", "Applying", "Submitted", "Admitted", "Waitlisted",
                   "Denied", "Committed", "Removed"]
# Schools Cian hasn't kept yet, or has removed, stay out of the timeline and calendar.
# ("Idea" is the old name for "Considering".)
UNDECIDED = ("Considering", "Idea")
OFF_LIST = UNDECIDED + ("Removed",)
SCHOOL_SYSTEMS = ["UC", "CSU", "California private", "Out of state", "Abroad", "Other"]
FEE_WAIVER_STATUSES = ["Not checked", "Eligible", "Requested", "Granted", "Not eligible"]
DEADLINE_KINDS = ["Application", "Music", "Financial aid", "Scholarship", "Other"]
TASK_CATEGORIES = ["Application", "High school", "Music", "Financial aid", "Testing", "General"]
QUESTION_TOPICS = ["General", "Application", "Music", "Financial aid", "Scholarships"]
# "Interested" is the only status that puts a scholarship's deadline on the timeline,
# header alerts and calendar. Older databases used Researching / Applying / Submitted.
SCHOLARSHIP_STATUSES = ["Not applied", "Interested", "Applied", "Awarded", "Not awarded", "Skip"]
OLD_SCHOLARSHIP_STATUSES = {"Researching": "Not applied", "Applying": "Interested",
                            "Submitted": "Applied"}
SCHOLARSHIP_TYPES = OrderedDict([
    ("music_competition", "Composition and music contests"),
    ("school_music_talent", "School music awards"),
    ("school_merit", "School merit awards"),
    ("state_aid", "State aid"),
    ("general_merit", "General scholarships"),
    ("fee_waiver", "Application fee waivers"),
    ("other", "Other"),
])


SCHOOL_ALIASES = {"UCSB": "UC Santa Barbara", "UCI": "UC Irvine", "CSULB": "CSU Long Beach",
                  "CSUN": "CSU Northridge"}


class School(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    system = db.Column(db.String(40), default="")
    degree = db.Column(db.String(255), default="")
    app_platform = db.Column(db.String(255), default="")
    music_requirement = db.Column(db.Text, default="")
    program_link = db.Column(db.String(500), default="")
    notes = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="Considering")
    fee_waiver = db.Column(db.String(30), default="Not checked")
    # How well the imported facts were checked ("verified", "partly verified", ...).
    data_status = db.Column(db.String(40), default="")
    country = db.Column(db.String(255), default="")
    city = db.Column(db.String(255), default="")
    school_type = db.Column(db.String(20), default="")  # public / private
    language = db.Column(db.String(255), default="")
    entry_term = db.Column(db.String(255), default="")
    cost = db.Column(db.Text, default="")
    us_aid = db.Column(db.Text, default="")
    # Extra steps for schools outside the US (diploma recognition, visa, entrance exam trip).
    abroad_steps = db.Column(db.Text, default="")
    # Deadline as the school states it, for dates too vague to put on the timeline.
    app_deadline_note = db.Column(db.Text, default="")
    # Facts we couldn't confirm on the school's own pages.
    to_confirm = db.Column(db.Text, default="")

    deadlines = db.relationship("Deadline", backref="school", cascade="all, delete-orphan",
                                order_by="Deadline.due_date")
    tasks = db.relationship("Task", backref="school", cascade="all, delete-orphan",
                            order_by="Task.done, Task.due_date")
    links = db.relationship("Link", backref="school", cascade="all, delete-orphan")
    questions = db.relationship("Question", backref="school", cascade="all, delete-orphan",
                                order_by="Question.created_at.desc()")

    @property
    def on_list(self):
        return self.status not in OFF_LIST

    @property
    def undecided(self):
        return self.status in UNDECIDED

    def open_items(self):
        return ([d for d in self.deadlines if not d.done]
                + [t for t in self.tasks if not t.done])

    def progress(self):
        total = len(self.deadlines) + len(self.tasks)
        done = total - len(self.open_items())
        return done, total

    def next_deadline(self):
        upcoming = [d for d in self.deadlines if not d.done and d.due_date >= date.today()]
        return min(upcoming, key=lambda d: d.due_date) if upcoming else None


class GameItem:
    """Columns shared by Deadline and Task for the points game (see planner/game.py).

    Cian marks an item done (done_at); a parent then verifies it (picking points
    between points_min and points_max) or sends it back with a note."""
    points_min = db.Column(db.Integer)
    points_max = db.Column(db.Integer)
    done_at = db.Column(db.DateTime)
    verify_status = db.Column(db.String(20), default="")  # "", pending, verified, rejected
    verified_points = db.Column(db.Integer)
    verified_by = db.Column(db.String(80), default="")
    verified_at = db.Column(db.DateTime)
    verify_note = db.Column(db.Text, default="")
    excused = db.Column(db.Boolean, default=False)  # done late: counts as on time; not done: out of the game


class Deadline(GameItem, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("school.id"), nullable=True)
    title = db.Column(db.String(255), nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    kind = db.Column(db.String(30), default="Application")
    done = db.Column(db.Boolean, default=False, nullable=False)
    notes = db.Column(db.Text, default="")


class Task(GameItem, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("school.id"), nullable=True)
    title = db.Column(db.String(255), nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    category = db.Column(db.String(30), default="General")
    done = db.Column(db.Boolean, default=False, nullable=False)
    notes = db.Column(db.Text, default="")


class Link(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("school.id"), nullable=True)
    label = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(500), nullable=False)


class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("school.id"), nullable=True)
    topic = db.Column(db.String(30), default="General")
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, default="")
    done = db.Column(db.Boolean, default=False, nullable=False)  # answered / resolved
    created_at = db.Column(db.DateTime, default=datetime.now)


class Scholarship(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    provider = db.Column(db.String(255), default="")
    amount = db.Column(db.String(255), default="")
    deadline = db.Column(db.Date, nullable=True)
    url = db.Column(db.String(500), default="")
    requirements = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="Not applied")
    notes = db.Column(db.Text, default="")
    category = db.Column(db.String(30), default="other")  # a SCHOLARSHIP_TYPES key
    apply_url = db.Column(db.String(500), default="")
    # Which schools it's for: school names, "UC" / "CSU" style groups, or "outside".
    applies_to = db.Column(db.Text, default="")
    # Deadline as the provider states it, for dates too vague to put on the timeline.
    deadline_note = db.Column(db.String(255), default="")
    # Whether the link opened when checked; "blocked..." means open it in a browser.
    link_check = db.Column(db.String(120), default="")

    @property
    def interested(self):
        return self.status == "Interested"

    @property
    def finished(self):
        return self.status in ("Applied", "Awarded", "Not awarded", "Skip")

    @property
    def needs_browser(self):
        check = (self.link_check or "").lower()
        return check.startswith("blocked") or check.startswith("not checked")

    @property
    def type_label(self):
        return SCHOLARSHIP_TYPES.get(self.category or "other", "Other")

    def for_school(self, school):
        """True when the scholarship is tied to this school, by name or by system."""
        for part in (self.applies_to or "").split(";"):
            part = part.strip()
            name = SCHOOL_ALIASES.get(part, part)
            if name.lower() == school.name.lower():
                return True
            if part == "UC and CSU schools" and school.system in ("UC", "CSU"):
                return True
            if part.startswith("UC, CSU") and school.system in ("UC", "CSU",
                                                                 "California private"):
                return True
        return False


class Setting(db.Model):
    """Small key/value settings, e.g. the game's pot and start date."""
    key = db.Column(db.String(40), primary_key=True)
    value = db.Column(db.String(255), default="")


class PausePeriod(db.Model):
    """While the game is paused; items due inside a period don't count either way."""
    id = db.Column(db.Integer, primary_key=True)
    start = db.Column(db.Date, nullable=False)
    end = db.Column(db.Date)  # None while still paused


class Payout(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    amount_cents = db.Column(db.Integer, nullable=False)
    paid_on = db.Column(db.Date, default=date.today)
    paid_by = db.Column(db.String(80), default="")
    note = db.Column(db.String(255), default="")


class GameLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    at = db.Column(db.DateTime, default=datetime.now)
    who = db.Column(db.String(80), default="")
    what = db.Column(db.String(500), nullable=False)
