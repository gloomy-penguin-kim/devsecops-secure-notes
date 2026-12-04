
def StringCompressor(s):

    if len(s) == 0: return "" 

    curr = s[0] 
    count = 1 
    i = 1
    output = "" 

    while i < len(s): 
        ch = s[i]

        if curr == ch: 
            count += 1 

        else: 
            output += curr + str(count)
            curr = ch 
            count = 1 
        i += 1 

    output += curr + str(count) 

    return output  
    
print(StringCompressor("aaabbccccd"))  # a3b2c4d1
print(StringCompressor("hello"))       # h1e1l2o1
print(StringCompressor("aaaa"))        # a4
print(StringCompressor(""))            # ""


def TwoSum(nums, target):
    seen = set() 
    d = dict() 
    for i,num in enumerate(nums): 
        t = target - num  
        if t in seen: 
            return [d[t][0], i]
        else: 
            if num not in d: 
                d[num] = []  
            d[num].append(i) 
        seen.add(num) 
    return [] 

print(TwoSum([2, 7, 11, 15], 9))  # [0, 1]
print(TwoSum([3, 2, 4], 6))       # [1, 2]
print(TwoSum([3, 3], 6))          # [0, 1]
print(TwoSum([1, 2, 3], 10))      # []
print("")

def BracketValidator(s):
    d = dict() 
    stack = [] 
    forward = ["(","[","{"]
    backward =  [")","]","}"]

    for ch in s:  
        if ch in forward: 
            stack.append(ch)
        elif ch in backward:
            i = backward.index(ch)  
            fch = forward[i]  
            if stack[-1] == fch:  
                stack.pop() 
            else: 
                return False 
    return len(stack) == 0 
            

print(BracketValidator("({[]})"))     # true
print(BracketValidator("([)]"))       # false
print(BracketValidator("{hello}"))    # true
print(BracketValidator("((())"))      # false
print(BracketValidator("hello"))      # true
print("")

def LongestUnique(s):
    seen = [] 
    ml = 0 

    for i,ch in enumerate(s): 

        if ch in seen: 
            ml = max(ml, len(seen))
            seen = [ch] 
        else: 
            seen.append(ch) 

    ml = max(ml, len(seen)) 

    return ml 

print(LongestUnique("abcabcbb"))  # 3
print(LongestUnique("bbbbb"))     # 1
print(LongestUnique("pwwkew"))    # 3
print(LongestUnique("abcdef"))    # 6
print(LongestUnique(""))          # 0