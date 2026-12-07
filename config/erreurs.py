from django.shortcuts import render


def interdit(request, exception):
    return render(request, "403.html", status=403)


def csrf(request, reason=""):
    return render(request, "403.html", {"csrf_expire": True}, status=403)
