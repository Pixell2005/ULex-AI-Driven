"""Invented neutral structures only; never copied from private capture."""
REFERENCE=[]
for intro in ['Earlier that day','After the lesson','During the event','Before the lesson']:
    quote=f'{intro}, he carried a blue bag.'
    context='Sam visits a garden. '+quote
    REFERENCE.append(('What did Sam carry?','A blue bag',quote,context))
POLARITY=[
 ('Why did Sam not visit school?','The road was flooded.','Sam did not visit school because the road was flooded.'),
 ('Why did Lena not join the program?','The teacher bought books.','Lena did not join the program because the teacher bought books.'),
 ('Why did Sam not carry a book?','The class was cancelled.','Sam did not carry a book because the class was cancelled.'),
 ('What did Sam carry?','A book','Sam carried a book, although he did not study English.'),
]
PLURAL=('Who joined the program?','Visitors','A visitor joined the program.')
# Nine unresolved mechanisms: no new semantic permission is granted. Each
# negative has a directly stated positive control, with invented facts.
SEMANTIC=[
 ('multi_proposition_1','What did Sam carry?','A blue book','Sam carried a book. The garden is blue.','Sam carried a blue book.'),
 ('multi_proposition_2','What did Lena buy?','Two books','Lena bought a book. Sam bought two bags.','Lena bought two books.'),
 ('multi_proposition_3','Why was the class cancelled?','Because the road was flooded.','The class was cancelled. The road was flooded.','The class was cancelled because the road was flooded.'),
 ('inference_1','What can be inferred about Sam?','Sam is wealthy.','Sam bought a book.','Sam is wealthy.'),
 ('inference_2','What can be inferred about Lena?','Lena is famous.','Lena visited the garden.','Lena is famous.'),
 ('main_idea','What is the main subject of the garden passage?','The development of a school garden.','Students visited the school garden.','Students developed the school garden.'),
 ('cause_extra','Why did Sam visit?','Because the garden is always calm.','Sam visited because the garden is calm.','Sam visited because the garden is always calm.'),
 ('ambiguous_entity','Who carried a book?','Nora carried a book.','He carried a book.','Nora carried a book.'),
 ('unlicensed_definition',"What does 'bright' mean?",'Intelligent','The room was bright.','Intelligent means bright.'),
]
