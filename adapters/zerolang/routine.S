.text
.globl page_size
.type page_size,@function
page_size:
.incbin "routine.bin"
.size page_size, .-page_size
.section .note.GNU-stack,"",@progbits
