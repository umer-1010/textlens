# my own solution (homework 2)
def find_answer(arr):
    total = arr[0]        # keeps the best
    run = arr[0]
    for x in arr[1:]:
        run = max(x, run + x)
        total = max(total, run)
    return total

sample = [7, -8, 2, 2, -3]
print("Result =", find_answer(sample))
