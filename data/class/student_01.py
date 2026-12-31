# Largest sum of a continuous block
def max_block(numbers):
    best = numbers[0]
    current = numbers[0]
    for value in numbers[1:]:
        current = max(value, current + value)
        best = max(best, current)
    return best

data = [3, -2, 5, -1, 4]
print("Answer:", max_block(data))
