from rest_framework.decorators import api_view
from rest_framework.response import Response
import calendar
from .models import ShiftType, Employee, Assignment
from .rules import check_row
from datetime import date, timedelta
from django.core.exceptions import ValidationError
from django.db.models import Sum, Count

def change_cell_value(start_date, shift_id):
    if shift_id == 2:
        return [
            (start_date, 2),
            (start_date + timedelta(days=1), 3),
            (start_date + timedelta(days=2), 6),
        ]
    else:
        return [(start_date, shift_id)]

# Получение базовой сетки без смен

@api_view(['GET'])
def schedule_view(request):

    try:
        year = int(request.query_params.get("year"))
        month = int(request.query_params.get("month"))
    except (TypeError, ValueError):
        return Response({"error": "Нужны числовые параметры year и month"}, status=400)

    if not (2000 <= year <= 2100 and 1 <= month <= 12):
        return Response({"error": "year от 2000 до 2100, month от 1 до 12"}, status=400)
    
    days_in_month = calendar.monthrange(year, month)[1]

    assignments = Assignment.objects.filter(date__year=year, date__month=month)
    rows = assignments.values("employee_id").annotate(total=Sum("shift_type__hours"))
    cover_rows = (
            assignments
            .filter(shift_type__duty_kind__in=["day", "night_start", "night_end"])
            .values("date", "shift_type__duty_kind")
            .annotate(n=Count("id"))
        )


    days = []
    shift_types = []
    employees = []

    cells_by_employee = {}
    totals = {}
    coverage = {}

    for day in range(1, days_in_month + 1):
            coverage[date(year, month, day).isoformat()] = {"day": 0, "night_start": 0, "night_end": 0}

    for row in cover_rows:
        coverage[row["date"].isoformat()][row["shift_type__duty_kind"]] = row["n"]

    for row in rows:
        totals[row["employee_id"]] = row["total"]

    for employee in Employee.objects.all():
        cells_by_employee[employee.id] = {}

    for a in assignments:
        cells_by_employee[a.employee_id][a.date.isoformat()] = a.shift_type_id

    for day in range(1, days_in_month + 1):
        days.append(date(year, month, day))

    for shift in ShiftType.objects.all():
        shift_types.append({
            "id": shift.id,
            "code": shift.shift_code,
            "name": shift.shift_name,
            "hours": shift.hours,
            "kind": shift.duty_kind,
        })

    for employee in Employee.objects.all():
        employees.append({
            "full_name": employee.full_name,
            "is_active": employee.is_active,
            "is_regular_duty": employee.is_regular_duty,
            "sort_order": employee.sort_order,
            "id": employee.id,
            "cells": cells_by_employee[employee.id],
            "total_hours": totals.get(employee.id, 0),
        })

    return Response({
        "year": year, 
        "month": month, 
        "days_in_month": days_in_month,
        "days": days,
        "shift_types": shift_types,
        "employees": employees,
        "coverage": coverage,
        "assigments_count": assignments.count()})

from django.db import transaction  # добавь к импортам вверху файла


@api_view(['PATCH'])
def assignment_view(request):
    employee_id = request.data.get('employee')
    date_str = request.data.get('date')
    shift_type_id = request.data.get('shift_type')

    if employee_id is None or date_str is None or shift_type_id is None:
        return Response(
            {"error": "Нужны поля employee, date и shift_type"},
            status=400,
        )

    try:
        new_type = ShiftType.objects.get(id=shift_type_id)
    except (ShiftType.DoesNotExist, ValueError, TypeError):
        return Response({"error": "Такого типа смены нет"}, status=400)

    try:
        start_date = date.fromisoformat(date_str)
    except (ValueError, TypeError):
        return Response({"error": "date должна быть датой ГГГГ-ММ-ДД"}, status=400)

    cells = change_cell_value(start_date, new_type.id)
    
    assignments = []
    for cell_date, cell_type_id in cells:
        try:
            assignment = Assignment.objects.get(employee_id=employee_id, date=cell_date)
        except Assignment.DoesNotExist:
            return Response(
                {"error": f"Ячейка на {cell_date.isoformat()} не найдена"},
                status=404,
            )
        except (ValueError, TypeError, ValidationError):
            return Response({"error": "employee должен быть числом"}, status=400)
        assignment.shift_type_id = cell_type_id
        assignments.append(assignment)

    # Потом сохраняем все разом: либо все записи, либо ни одной
    with transaction.atomic():
        for assignment in assignments:
            assignment.save()

                # Берём строку сотрудника вокруг изменённых дат и проверяем её
    first_date = min(a.date for a in assignments)
    last_date = max(a.date for a in assignments)
    window = Assignment.objects.filter(
        employee_id=employee_id,
        date__gte=first_date - timedelta(days=3),
        date__lte=last_date + timedelta(days=3),
    )
    row = {a.date: a.shift_type_id for a in window}
    violations = check_row(row)

    first = assignments[0]
    return Response({
        "employee": first.employee_id,
        "date": first.date.isoformat(),
        "shift_type": first.shift_type_id,
        "cells": [
            {
                "employee": a.employee_id,
                "date": a.date.isoformat(),
                "shift_type": a.shift_type_id,
            }
            for a in assignments
        ],
        "warnings": [
            {
                "date": v["date"].isoformat(),
                "rule": v["rule"],
                "message": v["message"],
            }
            for v in violations
        ],
    })