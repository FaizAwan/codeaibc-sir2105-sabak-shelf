NAV = {
    "superadmin": [
        ("/manage/", "Dashboard", "overview"), ("/manage/schools/", "Schools", "students"),
        ("/manage/books/", "Books", "book"), ("/manage/payments/", "Payments", "receipt"),
        ("/manage/demo-requests/", "Demo requests", "quiz"), ("/manage/plans/", "Plans", "layers"),
        ("/manage/lists/", "Classes and subjects", "list"),
    ],
    "school_admin": [
        ("/school/", "Overview", "overview"), ("/school/library/", "Library", "book"),
        ("/school/students/", "Students", "students"), ("/school/teachers/", "Teachers", "teacher"),
        ("/school/billing/", "Billing", "receipt"),
    ],
    "teacher": [("/school/", "Overview", "overview"), ("/school/library/", "Library", "book")],
    "student": [("/learn/", "My subjects", "book"), ("/learn/results/", "My results", "quiz")],
}


def navigation(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    links = NAV[user.role]
    matches = [url for url, _, _ in links if request.path_info.startswith(url)]
    current = max(matches, key=len, default="")
    return {"nav_links": [{"url": u, "label": l, "icon": i, "active": u == current} for u, l, i in links]}
