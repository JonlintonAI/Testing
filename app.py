import os
from datetime import datetime, date, timedelta
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
)
from models import db, Project, Task, Label, Comment, ActivityLog

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///projects.db"
app.config["SECRET_KEY"] = os.urandom(24)

db.init_app(app)

with app.app_context():
    db.create_all()


def log_activity(project_id, action, detail="", task_id=None):
    entry = ActivityLog(
        project_id=project_id, action=action, detail=detail, task_id=task_id
    )
    db.session.add(entry)


# ── Dashboard ──────────────────────────────────────────────────


@app.route("/")
def dashboard():
    projects = Project.query.order_by(Project.created_at.desc()).all()
    all_tasks = Task.query.all()

    total_tasks = len(all_tasks)
    done_tasks = sum(1 for t in all_tasks if t.status == "done")
    overdue_tasks = [t for t in all_tasks if t.is_overdue]
    in_progress_tasks = sum(1 for t in all_tasks if t.status == "in_progress")

    week_from_now = date.today() + timedelta(days=7)
    upcoming_tasks = (
        Task.query.filter(
            Task.due_date != None,
            Task.due_date <= week_from_now,
            Task.due_date >= date.today(),
            Task.status != "done",
        )
        .order_by(Task.due_date)
        .limit(10)
        .all()
    )

    recent_activity = (
        ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(15).all()
    )

    return render_template(
        "dashboard.html",
        projects=projects,
        total_tasks=total_tasks,
        done_tasks=done_tasks,
        overdue_tasks=overdue_tasks,
        in_progress_tasks=in_progress_tasks,
        upcoming_tasks=upcoming_tasks,
        recent_activity=recent_activity,
    )


# ── Project Routes ─────────────────────────────────────────────


@app.route("/projects")
def project_list():
    projects = Project.query.order_by(Project.created_at.desc()).all()
    return render_template("index.html", projects=projects)


@app.route("/projects/new", methods=["GET", "POST"])
def new_project():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Project name is required.", "error")
            return redirect(url_for("new_project"))
        project = Project(
            name=name,
            description=request.form.get("description", "").strip(),
        )
        db.session.add(project)
        db.session.flush()
        log_activity(project.id, "created_project", f'Created project "{name}"')
        db.session.commit()
        flash(f'Project "{project.name}" created.', "success")
        return redirect(url_for("view_project", project_id=project.id))
    return render_template("project_form.html", project=None)


@app.route("/projects/<int:project_id>")
def view_project(project_id):
    project = Project.query.get_or_404(project_id)

    status_filter = request.args.get("status", "all")
    priority_filter = request.args.get("priority", "all")
    label_filter = request.args.get("label", "all")
    sort_by = request.args.get("sort", "created")

    tasks = Task.query.filter_by(project_id=project.id)

    if status_filter != "all":
        tasks = tasks.filter_by(status=status_filter)
    if priority_filter != "all":
        tasks = tasks.filter_by(priority=priority_filter)

    tasks = tasks.all()

    if label_filter != "all":
        label_id = int(label_filter)
        tasks = [t for t in tasks if any(l.id == label_id for l in t.labels)]

    if sort_by == "priority":
        tasks.sort(key=lambda t: t.priority_order)
    elif sort_by == "due_date":
        tasks.sort(key=lambda t: (t.due_date is None, t.due_date))
    elif sort_by == "status":
        status_order = {"todo": 0, "in_progress": 1, "done": 2}
        tasks.sort(key=lambda t: status_order.get(t.status, 0))
    else:
        tasks.sort(key=lambda t: t.created_at, reverse=True)

    labels = Label.query.order_by(Label.name).all()

    return render_template(
        "project.html",
        project=project,
        tasks=tasks,
        labels=labels,
        status_filter=status_filter,
        priority_filter=priority_filter,
        label_filter=label_filter,
        sort_by=sort_by,
    )


@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
def edit_project(project_id):
    project = Project.query.get_or_404(project_id)
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Project name is required.", "error")
            return redirect(url_for("edit_project", project_id=project.id))
        project.name = name
        project.description = request.form.get("description", "").strip()
        log_activity(project.id, "updated_project", f'Updated project "{name}"')
        db.session.commit()
        flash("Project updated.", "success")
        return redirect(url_for("view_project", project_id=project.id))
    return render_template("project_form.html", project=project)


@app.route("/projects/<int:project_id>/delete", methods=["POST"])
def delete_project(project_id):
    project = Project.query.get_or_404(project_id)
    name = project.name
    db.session.delete(project)
    db.session.commit()
    flash(f'Project "{name}" deleted.', "success")
    return redirect(url_for("project_list"))


# ── Kanban Board ───────────────────────────────────────────────


@app.route("/projects/<int:project_id>/board")
def board(project_id):
    project = Project.query.get_or_404(project_id)
    todo = Task.query.filter_by(project_id=project.id, status="todo").order_by(Task.created_at.desc()).all()
    in_progress = Task.query.filter_by(project_id=project.id, status="in_progress").order_by(Task.created_at.desc()).all()
    done = Task.query.filter_by(project_id=project.id, status="done").order_by(Task.created_at.desc()).all()
    return render_template(
        "board.html",
        project=project,
        todo=todo,
        in_progress=in_progress,
        done=done,
    )


# ── Task Routes ────────────────────────────────────────────────


@app.route("/projects/<int:project_id>/tasks/new", methods=["GET", "POST"])
def new_task(project_id):
    project = Project.query.get_or_404(project_id)
    labels = Label.query.order_by(Label.name).all()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Task title is required.", "error")
            return redirect(url_for("new_task", project_id=project.id))
        due_date = None
        due_str = request.form.get("due_date", "").strip()
        if due_str:
            try:
                due_date = datetime.strptime(due_str, "%Y-%m-%d").date()
            except ValueError:
                flash("Invalid date format.", "error")
                return redirect(url_for("new_task", project_id=project.id))
        task = Task(
            title=title,
            description=request.form.get("description", "").strip(),
            priority=request.form.get("priority", "medium"),
            due_date=due_date,
            project_id=project.id,
        )
        label_ids = request.form.getlist("labels")
        for lid in label_ids:
            label = Label.query.get(int(lid))
            if label:
                task.labels.append(label)
        db.session.add(task)
        db.session.flush()
        log_activity(
            project.id, "created_task", f'Created task "{title}"', task_id=task.id
        )
        db.session.commit()
        flash(f'Task "{task.title}" created.', "success")
        return redirect(url_for("view_project", project_id=project.id))
    return render_template("task_form.html", project=project, task=None, labels=labels)


@app.route("/tasks/<int:task_id>")
def task_detail(task_id):
    task = Task.query.get_or_404(task_id)
    labels = Label.query.order_by(Label.name).all()
    activities = (
        ActivityLog.query.filter_by(task_id=task.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(20)
        .all()
    )
    return render_template(
        "task_detail.html", task=task, labels=labels, activities=activities
    )


@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
def edit_task(task_id):
    task = Task.query.get_or_404(task_id)
    labels = Label.query.order_by(Label.name).all()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Task title is required.", "error")
            return redirect(url_for("edit_task", task_id=task.id))
        task.title = title
        task.description = request.form.get("description", "").strip()
        task.priority = request.form.get("priority", "medium")
        old_status = task.status
        task.status = request.form.get("status", "todo")
        due_str = request.form.get("due_date", "").strip()
        if due_str:
            try:
                task.due_date = datetime.strptime(due_str, "%Y-%m-%d").date()
            except ValueError:
                flash("Invalid date format.", "error")
                return redirect(url_for("edit_task", task_id=task.id))
        else:
            task.due_date = None

        task.labels.clear()
        label_ids = request.form.getlist("labels")
        for lid in label_ids:
            label = Label.query.get(int(lid))
            if label:
                task.labels.append(label)

        detail = f'Updated task "{title}"'
        if old_status != task.status:
            detail += f" (status: {old_status} -> {task.status})"
        log_activity(task.project_id, "updated_task", detail, task_id=task.id)
        db.session.commit()
        flash("Task updated.", "success")
        return redirect(url_for("view_project", project_id=task.project_id))
    return render_template("task_form.html", project=task.project, task=task, labels=labels)


@app.route("/tasks/<int:task_id>/status", methods=["POST"])
def update_task_status(task_id):
    task = Task.query.get_or_404(task_id)
    new_status = request.form.get("status")
    if new_status in ("todo", "in_progress", "done"):
        old_status = task.status
        task.status = new_status
        log_activity(
            task.project_id,
            "status_change",
            f'"{task.title}" moved from {old_status} to {new_status}',
            task_id=task.id,
        )
        db.session.commit()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True, "status": new_status})

    return redirect(url_for("view_project", project_id=task.project_id))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    project_id = task.project_id
    log_activity(
        project_id, "deleted_task", f'Deleted task "{task.title}"', task_id=None
    )
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted.", "success")
    return redirect(url_for("view_project", project_id=project_id))


# ── Comments ───────────────────────────────────────────────────


@app.route("/tasks/<int:task_id>/comments", methods=["POST"])
def add_comment(task_id):
    task = Task.query.get_or_404(task_id)
    content = request.form.get("content", "").strip()
    if not content:
        flash("Comment cannot be empty.", "error")
        return redirect(url_for("task_detail", task_id=task.id))
    comment = Comment(content=content, task_id=task.id)
    db.session.add(comment)
    log_activity(
        task.project_id,
        "commented",
        f'Commented on "{task.title}"',
        task_id=task.id,
    )
    db.session.commit()
    flash("Comment added.", "success")
    return redirect(url_for("task_detail", task_id=task.id))


@app.route("/comments/<int:comment_id>/delete", methods=["POST"])
def delete_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    task_id = comment.task_id
    db.session.delete(comment)
    db.session.commit()
    flash("Comment deleted.", "success")
    return redirect(url_for("task_detail", task_id=task_id))


# ── Labels ─────────────────────────────────────────────────────


@app.route("/labels")
def label_list():
    labels = Label.query.order_by(Label.name).all()
    return render_template("labels.html", labels=labels)


@app.route("/labels/new", methods=["POST"])
def new_label():
    name = request.form.get("name", "").strip()
    color = request.form.get("color", "#0984e3").strip()
    if not name:
        flash("Label name is required.", "error")
        return redirect(url_for("label_list"))
    if Label.query.filter_by(name=name).first():
        flash("A label with that name already exists.", "error")
        return redirect(url_for("label_list"))
    label = Label(name=name, color=color)
    db.session.add(label)
    db.session.commit()
    flash(f'Label "{name}" created.', "success")
    return redirect(url_for("label_list"))


@app.route("/labels/<int:label_id>/delete", methods=["POST"])
def delete_label(label_id):
    label = Label.query.get_or_404(label_id)
    db.session.delete(label)
    db.session.commit()
    flash("Label deleted.", "success")
    return redirect(url_for("label_list"))


# ── Search ─────────────────────────────────────────────────────


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    tasks = []
    projects = []
    if q:
        tasks = Task.query.filter(
            (Task.title.ilike(f"%{q}%")) | (Task.description.ilike(f"%{q}%"))
        ).all()
        projects = Project.query.filter(
            (Project.name.ilike(f"%{q}%")) | (Project.description.ilike(f"%{q}%"))
        ).all()
    return render_template("search.html", q=q, tasks=tasks, projects=projects)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=8080)
