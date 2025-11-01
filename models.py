from app import db
from datetime import datetime, timedelta

# 1. Book Model
class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(100), nullable=False)
    isbn = db.Column(db.String(13), unique=True, nullable=False)
    status = db.Column(db.String(20), default='Available', nullable=False) # 'Available' or 'Unavailable'
    
    # Relationship: A book can be in many loans
    loans = db.relationship('Loan', backref='book', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'author': self.author,
            'isbn': self.isbn,
            'status': self.status
        }

# 2. Member Model
class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    # We add password here for Prompt 9 (Login)
    password = db.Column(db.String(200), nullable=False) 
    join_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship: A member can have many loans
    loans = db.relationship('Loan', backref='member', lazy=True)
    # Relationship: A member can have many event registrations
    registrations = db.relationship('EventRegistration', backref='member', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'join_date': self.join_date.isoformat()
        }

# 3. Loan Model (Association Table for Book <-> Member)
class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey('member.id'), nullable=False)
    issue_date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime, default=lambda: datetime.utcnow() + timedelta(days=14))
    return_date = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'book_id': self.book_id,
            'member_id': self.member_id,
            'issue_date': self.issue_date.isoformat(),
            'due_date': self.due_date.isoformat(),
            'return_date': self.return_date.isoformat() if self.return_date else None,
            # We can include book and member details easily thanks to the backrefs
            'book_title': self.book.title,
            'member_name': self.member.name
        }

# 4. Event Model
class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    date = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(200), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    
    # Relationship: An event can have many registrations
    # lazy='dynamic' allows us to run .count() on registrations easily
    registrations = db.relationship('EventRegistration', backref='event', lazy='dynamic')

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'date': self.date.isoformat(),
            'location': self.location,
            'capacity': self.capacity,
            'registrations_count': self.registrations.count() # Easy to get count
        }

# 5. EventRegistration Model (Association Table for Member <-> Event)
class EventRegistration(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    member_id = db.Column(db.Integer, db.ForeignKey('member.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    registration_date = db.Column(db.DateTime, default=datetime.utcnow)
    checked_in = db.Column(db.Boolean, default=False, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'member_id': self.member_id,
            'event_id': self.event_id,
            'registration_date': self.registration_date.isoformat(),
            'checked_in': self.checked_in,
            # Include event and member details
            'event_title': self.event.title,
            'member_name': self.member.name
        }
