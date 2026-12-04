a = 1071
b = 462
r = 0
i = 0

while b != 0:
    r = a % b
    a = b
    b = r
    i=i+1

print(a)
print(i)  # 21
