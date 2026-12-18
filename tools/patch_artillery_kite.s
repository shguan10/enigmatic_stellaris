# Code cave for tools/patch_artillery_kite.py (Stellaris 4.0.23 Linux). The script assembles this
# with `as` + `ld -Ttext=<CAVE>` and writes the bytes into the padding after the executable segment.
#
# nearest_score: stands in for CShipTargeting::ComputePotentialTargetScore (same arguments: rdi =
# the ship, rsi = the target's SSinglePotentialShipData, rdx = its SSinglePotentialTargetData,
# rcx = the score to write, r8 = the random-weight flag) in both loops of CalcBestTarget. It calls
# the original first, so every target it refuses stays refused. When the ship's attack move pattern
# is maintain_distance, it then replaces the score with 2^46 / (d^2 + 1), d the ship-to-target
# distance (fixed point, shifted right 8 bits before squaring), so the nearest target scores
# highest. CalcBestTarget's own current-target multiplier still applies afterwards.

	.text
	.globl _start
_start:
nearest_score:
	push	%rbx
	push	%r12
	push	%r13
	push	%r14
	push	%r15
	mov	%rdi, %rbx		# the ship
	mov	%rsi, %r12		# the target's potential ship data
	mov	%rcx, %r13		# where the score goes
	call	0x1966c70		# CShipTargeting::ComputePotentialTargetScore
	test	%al, %al
	jz	9f			# refused: stay refused
	mov	0x570(%rbx), %rax	# CShip -> CShipBehavior
	test	%rax, %rax
	jz	8f
	mov	0x88(%rax), %rax	# behaviour's attack move pattern
	test	%rax, %rax
	jz	8f
	cmpq	$0x3b763c0, (%rax)	# CMovementPatternMaintainDistance vtable
	jne	8f
	mov	0x4a547b8, %rcx		# TPdxRef<CShip>::_pDatabase
	test	%rcx, %rcx
	jz	8f
	mov	0x38(%r12), %eax	# target ship id
	mov	%eax, %edx
	and	$0xffffff, %edx
	cmp	0x20(%rcx), %edx
	jae	8f
	mov	0x18(%rcx), %rcx
	shl	$4, %rdx
	mov	0x8(%rcx,%rdx,1), %r14	# target CShip
	test	%r14, %r14
	jz	8f
	cmp	%eax, 0x20(%r14)
	jne	8f
	mov	(%r14), %rax
	mov	%r14, %rdi
	call	*0xa8(%rax)		# target's coordinate
	mov	0x8(%rax), %r14
	mov	0x10(%rax), %r15
	mov	(%rbx), %rax
	mov	%rbx, %rdi
	call	*0xa8(%rax)		# own coordinate
	sub	0x8(%rax), %r14
	sub	0x10(%rax), %r15
	sar	$8, %r14
	imul	%r14, %r14
	sar	$8, %r15
	imul	%r15, %r15
	add	%r15, %r14
	add	$1, %r14
	movabs	$0x400000000000, %rax
	xor	%edx, %edx
	div	%r14
	mov	%rax, (%r13)
8:	mov	$1, %al
9:	pop	%r15
	pop	%r14
	pop	%r13
	pop	%r12
	pop	%rbx
	ret
