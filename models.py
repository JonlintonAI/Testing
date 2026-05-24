from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date

db = SQLAlchemy()

task_labels = db.Table(
    "task_labels",
    db.Column("task_id", db.Integer, db.ForeignKey("task.id"), primary_key=True),
    db.Column("label_id", db.Integer, db.ForeignKey("label.id"), primary_key=True),
)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    tasks = db.relationship(
        "Task", backref="project", cascade="all, delete-orphan", lazy=True
    )
    activities = db.relationship(
        "ActivityLog", backref="project", cascade="all, delete-orphan", lazy=True
    )

    @property
    def task_counts(self):
        counts = {"todo": 0, "in_progress": 0, "done": 0, "total": 0}
        for task in self.tasks:
            counts["total"] += 1
            counts[task.status] += 1
        return counts

    @property
    def progress(self):
        total = len(self.tasks)
        if total == 0:
            return 0
        done = sum(1 for t in self.tasks if t.status == "done")
        return int((done / total) * 100)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="todo")
    priority = db.Column(db.String(20), default="medium")
    due_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    labels = db.relationship("Label", secondary=task_labels, back_populates="tasks")
    comments = db.relationship(
        "Comment",
        backref="task",
        cascade="all, delete-orphan",
        lazy=True,
        order_by="Comment.created_at.desc()",
    )

    @property
    def is_overdue(self):
        if self.due_date and self.status != "done":
            return self.due_date < date.today()
        return False

    @property
    def priority_order(self):
        return {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(
            self.priority, 2
        )


class Label(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    color = db.Column(db.String(7), default="#0984e3")
    tasks = db.relationship("Task", secondary=task_labels, back_populates="labels")


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(100), default="User")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    task_id = db.Column(db.Integer, db.ForeignKey("task.id"), nullable=False)


class ActivityLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    action = db.Column(db.String(50), nullable=False)
    detail = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    project_id = db.Column(
        db.Integer, db.ForeignKey("project.id", ondelete="CASCADE"), nullable=True
    )
    task_id = db.Column(db.Integer, nullable=True)
