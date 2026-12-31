def read_marks():
    marks = input("Enter marks separated by spaces: ").split()
    return [int(m) for m in marks]

def arrange(values):
    size = len(values)
    for a in range(size):
        changed = False
        for b in range(0, size - a - 1):
            if values[b] > values[b + 1]:
                values[b], values[b + 1] = values[b + 1], values[b]
                changed = True
        if not changed:
            break
    return values

print("Sorted marks:", arrange(read_marks()))
