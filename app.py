import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from models import db, Project, Task

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///projects.db"
app.config["SECRET_KEY"] = os.urandom(24)

db.init_app(app)

with app.app_context():
    db.create_all()


# ── Project Routes ──────────────────────────────────────────────


@app.route("/")
def index():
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
        db.session.commit()
        flash(f'Project "{project.name}" created.', "success")
        return redirect(url_for("view_project", project_id=project.id))
    return render_template("project_form.html", project=None)


@app.route("/projects/<int:project_id>")
def view_project(project_id):
    project = Project.query.get_or_404(project_id)

    status_filter = request.args.get("status", "all")
    priority_filter = request.args.get("priority", "all")
    sort_by = request.args.get("sort", "created")

    tasks = Task.query.filter_by(project_id=project.id)

    if status_filter != "all":
        tasks = tasks.filter_by(status=status_filter)
    if priority_filter != "all":
        tasks = tasks.filter_by(priority=priority_filter)

    if sort_by == "priority":
        tasks = tasks.all()
        tasks.sort(key=lambda t: t.priority_order)
    elif sort_by == "due_date":
        tasks = tasks.all()
        tasks.sort(key=lambda t: (t.due_date is None, t.due_date))
    elif sort_by == "status":
        status_order = {"todo": 0, "in_progress": 1, "done": 2}
        tasks = tasks.all()
        tasks.sort(key=lambda t: status_order.get(t.status, 0))
    else:
        tasks = tasks.order_by(Task.created_at.desc()).all()

    return render_template(
        "project.html",
        project=project,
        tasks=tasks,
        status_filter=status_filter,
        priority_filter=priority_filter,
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
    return redirect(url_for("index"))


# ── Task Routes ─────────────────────────────────────────────────


@app.route("/projects/<int:project_id>/tasks/new", methods=["GET", "POST"])
def new_task(project_id):
    project = Project.query.get_or_404(project_id)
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
        db.session.add(task)
        db.session.commit()
        flash(f'Task "{task.title}" created.', "success")
        return redirect(url_for("view_project", project_id=project.id))
    return render_template("task_form.html", project=project, task=None)


@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
def edit_task(task_id):
    task = Task.query.get_or_404(task_id)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Task title is required.", "error")
            return redirect(url_for("edit_task", task_id=task.id))
        task.title = title
        task.description = request.form.get("description", "").strip()
        task.priority = request.form.get("priority", "medium")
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
        db.session.commit()
        flash("Task updated.", "success")
        return redirect(url_for("view_project", project_id=task.project_id))
    return render_template("task_form.html", project=task.project, task=task)


@app.route("/tasks/<int:task_id>/status", methods=["POST"])
def update_task_status(task_id):
    task = Task.query.get_or_404(task_id)
    new_status = request.form.get("status")
    if new_status in ("todo", "in_progress", "done"):
        task.status = new_status
        db.session.commit()
    return redirect(url_for("view_project", project_id=task.project_id))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    project_id = task.project_id
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted.", "success")
    return redirect(url_for("view_project", project_id=project_id))


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=8080)
