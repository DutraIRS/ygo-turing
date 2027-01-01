; a := a + b, by moving b into a one unit at a time
loop:   dec b, done
        inc a
        jmp loop
done:   halt
