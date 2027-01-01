; iterates the Collatz map on a until it reaches 1; b is scratch space
start:          dec a, halt
atLeastOne:     dec a, halt
restoreFirst:   inc a
restoreSecond:  inc a
halve:          dec a, even
halveSecond:    dec a, odd
countPair:      inc b
                jmp halve
even:           dec b, start
evenAdd:        inc a
                jmp even
odd:            dec b, four1
six1:           inc a
six2:           inc a
six3:           inc a
six4:           inc a
six5:           inc a
six6:           inc a
                jmp odd
four1:          inc a
four2:          inc a
four3:          inc a
four4:          inc a
                jmp start
halt:           halt
