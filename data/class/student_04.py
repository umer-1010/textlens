def binary_search(sorted_list, target):
    low, high = 0, len(sorted_list) - 1
    while low <= high:
        middle = (low + high) // 2
        if sorted_list[middle] == target:
            return middle
        if sorted_list[middle] < target:
            low = middle + 1
        else:
            high = middle - 1
    return -1

print(binary_search([2, 4, 6, 8, 10], 8))
