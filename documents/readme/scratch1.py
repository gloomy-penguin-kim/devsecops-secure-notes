def QuestionsMarks(strParam):

    last = None
    found = False
    qmarks = 0

    for ch in strParam: 

        if ch.isdigit(): 

            i = int(ch) 

            if qmarks == 3: 
                if last is not None: 
                    if last + i == 10: 
                        found = True 
                qmarks = 0 
                last = i  

            else: 
                if last is not None: 
                    if last + i == 10: 
                        return False 
                qmarks = 0 
                last = i  

        elif ch == "?":
            qmarks += 1 
        


    # code goes here
    return found 

# keep this function call here 
print(QuestionsMarks("acc?7??sss?3rr1??????5"))
print(QuestionsMarks("aa6?9"))