from datetime import timedelta

# првоерка цепочки 2-3-В: убеждаемся, что после 2 идут 3 и В соответственно, цепочка полная
def check_incomplete_chain(cells):
    violations = []
    for day, shift_id in cells.items():
        if shift_id == 2:
            next_day = day + timedelta(days=1)
            if next_day in cells and cells[next_day] != 3:
                violations.append({
                    "date": next_day,
                    "rule": "incomplete_chain",
                    "message": "After 2 there must be 3",
                })

            second_next_day = day + timedelta(days=2)
            if second_next_day in cells and cells[second_next_day] != 6:
                violations.append({
                    "date": second_next_day,
                    "rule": "incomplete_chain",
                    "message": "after 3 there must be B"
                })
    violations.sort(key=lambda v: v["date"])
    return violations

# Поверка что перед 3 точно стоит 2 - страховка от ручных изменений

def check_three_without_two(cells):
    violations = []
    for day, shift_id in cells.items():          
        if shift_id == 3:                        
            previous_day = day - timedelta(days=1)
            if previous_day in cells and cells[previous_day] != 2:
                violations.append({
                    "date": day,                 # было previous_day
                    "rule": "three_without_two",
                    "message": "Before 3 there must be 2",
                })
    return violations


def check_row(cells):
    violations = []
    violations += check_incomplete_chain(cells)
    violations += check_three_without_two(cells)
    violations.sort(key=lambda v: v["date"])
    return violations