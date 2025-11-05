import os
import uuid
import random
from datetime import datetime, timedelta
from flask import Flask, jsonify, request, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import desc

# --- App Initialization ---
app = Flask(__name__, template_folder='templates')
CORS(app)

# --- Database Configuration ---
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'library.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# --- Database Models ---

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    isbn = db.Column(db.String(13), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), default='Available') # Available, Loaned
    
    loans = db.relationship('Loan', back_populates='book')
    
    def to_dict(self):
        return {
            'id': self.id,
            'isbn': self.isbn,
            'title': self.title,
            'author': self.author,
            'status': self.status
        }

class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    join_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    loans = db.relationship('Loan', back_populates='member')
    event_passes = db.relationship('EventPass', back_populates='member')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'join_date': self.join_date.isoformat()
        }

class Loan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey('member.id'), nullable=False)
    issue_date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime, default=lambda: datetime.utcnow() + timedelta(days=14))
    return_date = db.Column(db.DateTime, nullable=True)
    
    book = db.relationship('Book', back_populates='loans')
    member = db.relationship('Member', back_populates='loans')

    def to_dict_detailed(self):
        return {
            'id': self.id,
            'book_id': self.book_id,
            'member_id': self.member_id,
            'issue_date': self.issue_date.isoformat(),
            'due_date': self.due_date.isoformat(),
            'return_date': self.return_date.isoformat() if self.return_date else None,
            'book_title': self.book.title,
            'member_name': self.member.name
        }

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    date = db.Column(db.DateTime, nullable=False)
    
    registrations = db.relationship('EventPass', back_populates='event')

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'date': self.date.isoformat()
        }

class EventPass(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey('member.id'), nullable=False)
    token = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    status = db.Column(db.String(20), default='Issued') # Issued, Verified
    
    event = db.relationship('Event', back_populates='registrations')
    member = db.relationship('Member', back_populates='event_passes')
    
    def to_dict_detailed(self):
        return {
            'id': self.id,
            'event_id': self.event_id,
            'event_name': self.event.name,
            'member_id': self.member_id,
            'member_name': self.member.name,
            'token': self.token,
            'status': self.status
        }

# --- NEW: Activity Log Model ---
class ActivityLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    type = db.Column(db.String(50), nullable=False) # e.g., 'BOOK_ADDED', 'LOAN_ISSUED'
    message = db.Column(db.String(300), nullable=False)
    icon = db.Column(db.String(50), default='fa-info-circle') # Font Awesome icon class
    color = db.Column(db.String(20), default='blue') # Color hint

    def to_dict(self):
        return {
            'id': self.id,
            'timestamp': self.timestamp.isoformat(),
            'type': self.type,
            'message': self.message,
            'icon': self.icon,
            'color': self.color
        }

# --- Helper: Log Activity ---
def log_activity(type, message, icon, color):
    try:
        log_entry = ActivityLog(type=type, message=message, icon=icon, color=color)
        db.session.add(log_entry)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"Error logging activity: {e}")

# --- Main App Routes ---
@app.route('/')
def index():
    return render_template('index.html')
    
@app.route('/verify')
def verify_page():
    return render_template('verify.html')

# --- API: Dashboard ---

@app.route('/api/dashboard_chart_data', methods=['GET'])
def get_chart_data():
    """Generates fake data for the dashboard chart."""
    today = datetime.utcnow().date()
    labels = [(today - timedelta(days=i)).strftime('%b %d') for i in range(6, -1, -1)]
    
    new_books_data = [random.randint(2, 10) for _ in range(7)]
    new_members_data = [random.randint(1, 8) for _ in range(7)]
    
    return jsonify({
        'labels': labels,
        'datasets': [
            {
                'label': 'New Books Added',
                'data': new_books_data,
                'backgroundColor': 'rgba(79, 70, 229, 0.8)', # Indigo
                'borderColor': 'rgba(79, 70, 229, 1)',
                'borderWidth': 1,
                'borderRadius': 4
            },
            {
                'label': 'New Members Joined',
                'data': new_members_data,
                'backgroundColor': 'rgba(34, 197, 94, 0.8)', # Green
                'borderColor': 'rgba(34, 197, 94, 1)',
                'borderWidth': 1,
                'borderRadius': 4
            }
        ]
    })

@app.route('/api/activity', methods=['GET'])
def get_activity():
    """Gets the 5 most recent activity logs."""
    try:
        logs = ActivityLog.query.order_by(desc(ActivityLog.timestamp)).limit(5).all()
        return jsonify([log.to_dict() for log in logs])
    except Exception as e:
        return jsonify({'message': str(e)}), 500


# --- API: Book Management ---

@app.route('/api/books', methods=['POST'])
def add_book():
    data = request.json
    if not data or not data.get('isbn') or not data.get('title') or not data.get('author'):
        return jsonify({'message': 'Missing data'}), 400
    
    if Book.query.filter_by(isbn=data['isbn']).first():
        return jsonify({'message': 'Book with this ISBN already exists'}), 409

    new_book = Book(
        isbn=data['isbn'],
        title=data['title'],
        author=data['author']
    )
    db.session.add(new_book)
    db.session.commit()
    
    log_activity(
        'BOOK_ADDED', 
        f"New book added: \"{new_book.title}\"",
        'fa-book', 
        'blue'
    )
    
    return jsonify(new_book.to_dict()), 201

@app.route('/api/books', methods=['GET'])
def get_books():
    try:
        books = Book.query.all()
        return jsonify([book.to_dict() for book in books])
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/books/<int:id>', methods=['GET'])
def get_book(id):
    book = db.session.get(Book, id)
    if not book:
        return jsonify({'message': 'Book not found'}), 404
    return jsonify(book.to_dict())

@app.route('/api/books/<int:id>', methods=['PUT'])
def update_book(id):
    book = db.session.get(Book, id)
    if not book:
        return jsonify({'message': 'Book not found'}), 404
    
    data = request.json
    if Book.query.filter(Book.isbn == data['isbn'], Book.id != id).first():
        return jsonify({'message': 'ISBN already in use by another book'}), 409

    book.isbn = data.get('isbn', book.isbn)
    book.title = data.get('title', book.title)
    book.author = data.get('author', book.author)
    book.status = data.get('status', book.status)
    
    db.session.commit()
    
    log_activity(
        'BOOK_UPDATED', 
        f"Book details updated for \"{book.title}\"",
        'fa-edit', 
        'gray'
    )
    
    return jsonify(book.to_dict())

@app.route('/api/books/<int:id>', methods=['DELETE'])
def delete_book(id):
    book = db.session.get(Book, id)
    if not book:
        return jsonify({'message': 'Book not found'}), 404
    
    if book.status == 'Loaned':
        return jsonify({'message': 'Cannot delete a book that is currently on loan'}), 400

    # Check for related loans (even returned ones) and delete them first
    Loan.query.filter_by(book_id=id).delete()
    
    book_title = book.title # Get title before deleting
    
    db.session.delete(book)
    db.session.commit()
    
    log_activity(
        'BOOK_DELETED', 
        f"Book deleted: \"{book_title}\"",
        'fa-trash', 
        'red'
    )
    
    return jsonify({'message': 'Book deleted successfully'})

# --- API: Member Management ---

@app.route('/api/members', methods=['POST'])
def add_member():
    data = request.json
    if not data or not data.get('name') or not data.get('email') or not data.get('password'):
        return jsonify({'message': 'Missing data'}), 400
    
    if Member.query.filter_by(email=data['email']).first():
        return jsonify({'message': 'Email already registered'}), 409
    
    new_member = Member(
        name=data['name'],
        email=data['email']
    )
    new_member.set_password(data['password'])
    
    db.session.add(new_member)
    db.session.commit()
    
    log_activity(
        'MEMBER_ADDED', 
        f"New member joined: {new_member.name}",
        'fa-user-plus', 
        'green'
    )
    
    return jsonify(new_member.to_dict()), 201

@app.route('/api/members', methods=['GET'])
def get_members():
    try:
        members = Member.query.all()
        return jsonify([member.to_dict() for member in members])
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/members/<int:id>', methods=['GET'])
def get_member(id):
    member = db.session.get(Member, id)
    if not member:
        return jsonify({'message': 'Member not found'}), 404
    return jsonify(member.to_dict())

@app.route('/api/members/<int:id>', methods=['PUT'])
def update_member(id):
    member = db.session.get(Member, id)
    if not member:
        return jsonify({'message': 'Member not found'}), 404
        
    data = request.json
    if Member.query.filter(Member.email == data['email'], Member.id != id).first():
        return jsonify({'message': 'Email already in use by another member'}), 409
        
    member.name = data.get('name', member.name)
    member.email = data.get('email', member.email)
    
    if data.get('password'):
        member.set_password(data['password'])
        
    db.session.commit()
    
    log_activity(
        'MEMBER_UPDATED', 
        f"Member details updated for {member.name}",
        'fa-user-edit', 
        'gray'
    )
    
    return jsonify(member.to_dict())

@app.route('/api/members/<int:id>', methods=['DELETE'])
def delete_member(id):
    member = db.session.get(Member, id)
    if not member:
        return jsonify({'message': 'Member not found'}), 404
        
    # Check for active loans
    if Loan.query.filter_by(member_id=id, return_date=None).first():
        return jsonify({'message': 'Cannot delete member with active loans'}), 400

    # Clean up related data
    Loan.query.filter_by(member_id=id).delete()
    EventPass.query.filter_by(member_id=id).delete()
    
    member_name = member.name
    
    db.session.delete(member)
    db.session.commit()
    
    log_activity(
        'MEMBER_DELETED', 
        f"Member deleted: {member_name}",
        'fa-user-times', 
        'red'
    )
    
    return jsonify({'message': 'Member deleted successfully'})

# --- API: Circulation (Loan) ---

@app.route('/api/issue', methods=['POST'])
def issue_book():
    data = request.json
    book_id = data.get('book_id')
    member_id = data.get('member_id')
    
    if not book_id or not member_id:
        return jsonify({'message': 'Book ID and Member ID are required'}), 400
        
    book = db.session.get(Book, book_id)
    if not book:
        return jsonify({'message': 'Book not found'}), 404
        
    member = db.session.get(Member, member_id)
    if not member:
        return jsonify({'message': 'Member not found'}), 404
        
    if book.status == 'Loaned':
        return jsonify({'message': 'Book is already on loan'}), 400
        
    # Check if this member already has this book on loan
    existing_loan = Loan.query.filter_by(book_id=book_id, member_id=member_id, return_date=None).first()
    if existing_loan:
        return jsonify({'message': 'Member already has this book on loan'}), 400

    new_loan = Loan(book_id=book_id, member_id=member_id)
    book.status = 'Loaned'
    
    db.session.add(new_loan)
    db.session.commit()
    
    log_activity(
        'LOAN_ISSUED', 
        f"Book \"{book.title}\" issued to {member.name}",
        'fa-check-circle', 
        'indigo'
    )
    
    return jsonify(new_loan.to_dict_detailed()), 201

@app.route('/api/return', methods=['POST'])
def return_book():
    data = request.json
    # Can accept either loan_id or book_id
    loan_id = data.get('loan_id')
    
    if not loan_id:
        return jsonify({'message': 'Loan ID or Book ID is required'}), 400
        
    # Try to find the active loan by Loan ID first, then by Book ID
    loan = Loan.query.filter(
        (Loan.id == loan_id) | (Loan.book_id == loan_id),
        Loan.return_date == None
    ).first()
    
    if not loan:
        # Check if the book exists but is just not on loan
        book = db.session.get(Book, loan_id)
        if book and book.status == 'Available':
             return jsonify({'message': 'Book is already marked as Available'}), 400
        return jsonify({'message': 'Active loan not found with this ID'}), 404
        
    loan.return_date = datetime.utcnow()
    loan.book.status = 'Available'
    
    db.session.commit()
    
    log_activity(
        'LOAN_RETURNED', 
        f"Book \"{loan.book.title}\" returned by {loan.member.name}",
        'fa-undo-alt', 
        'yellow'
    )
    
    return jsonify(loan.to_dict_detailed())

@app.route('/api/loans', methods=['GET'])
def get_active_loans():
    try:
        loans = Loan.query.filter_by(return_date=None).all()
        return jsonify([loan.to_dict_detailed() for loan in loans])
    except Exception as e:
        return jsonify({'message': str(e)}), 500

# --- API: Event & Pass ---

@app.route('/api/events', methods=['POST'])
def create_event():
    data = request.json
    if not data or not data.get('name') or not data.get('date'):
        return jsonify({'message': 'Event name and date are required'}), 400
    
    try:
        event_date = datetime.fromisoformat(data['date'])
    except ValueError:
        return jsonify({'message': 'Invalid date format. Use YYYY-MM-DD.'}), 400

    new_event = Event(name=data['name'], date=event_date)
    db.session.add(new_event)
    db.session.commit()
    
    log_activity(
        'EVENT_CREATED', 
        f"New event created: \"{new_event.name}\"",
        'fa-calendar-plus', 
        'purple'
    )
    
    return jsonify(new_event.to_dict()), 201

@app.route('/api/events', methods=['GET'])
def get_events():
    try:
        events = Event.query.order_by(Event.date.desc()).all()
        return jsonify([event.to_dict() for event in events])
    except Exception as e:
        return jsonify({'message': str(e)}), 500

@app.route('/api/register_event', methods=['POST'])
def register_for_event():
    data = request.json
    event_id = data.get('event_id')
    member_id = data.get('member_id')
    
    if not event_id or not member_id:
        return jsonify({'message': 'Event ID and Member ID are required'}), 400
        
    event = db.session.get(Event, event_id)
    if not event:
        return jsonify({'message': 'Event not found'}), 404
        
    member = db.session.get(Member, member_id)
    if not member:
        return jsonify({'message': 'Member not found'}), 404
        
    # Check if already registered
    existing_pass = EventPass.query.filter_by(event_id=event_id, member_id=member_id).first()
    if existing_pass:
        return jsonify({'message': 'Member is already registered for this event'}), 409
        
    new_pass = EventPass(event_id=event_id, member_id=member_id)
    db.session.add(new_pass)
    db.session.commit()
    
    log_activity(
        'PASS_GENERATED', 
        f"Event pass generated for {member.name} for \"{event.name}\"",
        'fa-ticket-alt', 
        'purple'
    )
    
    return jsonify(new_pass.to_dict_detailed()), 201

@app.route('/api/events/<int:event_id>/registrations', methods=['GET'])
def get_event_registrations(event_id):
    event = db.session.get(Event, event_id)
    if not event:
        return jsonify({'message': 'Event not found'}), 404
        
    passes = EventPass.query.filter_by(event_id=event_id).all()
    return jsonify([p.to_dict_detailed() for p in passes])

# --- API: Pass Verification ---
@app.route('/api/verify_pass', methods=['POST'])
def verify_pass():
    data = request.json
    token = data.get('token')
    
    if not token:
        return jsonify({'message': 'Token is required'}), 400
        
    event_pass = EventPass.query.filter_by(token=token).first()
    
    if not event_pass:
        return jsonify({'status': 'error', 'message': 'Invalid Pass: Token not found.'}), 404
        
    if event_pass.status == 'Verified':
        return jsonify({
            'status': 'warning', 
            'message': 'Pass Already Verified',
            'member_name': event_pass.member.name,
            'event_name': event_pass.event.name
        }), 200 # Still a success, but with a warning

    event_pass.status = 'Verified'
    db.session.commit()
    
    log_activity(
        'PASS_VERIFIED', 
        f"Pass verified for {event_pass.member.name} at \"{event_pass.event.name}\"",
        'fa-qrcode', 
        'green'
    )
    
    return jsonify({
        'status': 'success',
        'message': 'Pass Verified Successfully!',
        'member_name': event_pass.member.name,
        'event_name': event_pass.event.name
    })

# --- Run the App ---
if __name__ == '__main__':
    app.run(debug=True)