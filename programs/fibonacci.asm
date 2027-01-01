; x := F(n), the n-th Fibonacci number, for the input n
registers x y t n
        inc y               ; x = F(0) = 0, y = F(1) = 1
loop:   dec n, done         ; repeat n times: (x, y) := (y, x + y)
move:   dec x, add          ; t := x, x := 0
        inc t
        jmp move
add:    dec y, back         ; x := y, t := t + y, y := 0
        inc x
        inc t
        jmp add
back:   dec t, loop         ; y := t, t := 0
        inc y
        jmp back
done:   halt
