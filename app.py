import os
from flask import Flask, jsonify, request, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import uuid

# --- App Initialization ---
app = Flask(__name__, template_folder='templates')
CORS(app) # Enable CORS for all routes

# --- Database Configuration ---
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'library.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'a-very-secret-key-that-you-should-change' # Change this!

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# --- Database Models ---

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    isbn = db.Column(db.String(13), unique=True, nullable=False)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(20), default='Available') # Available, On Loan
    loans = db.relationship('Loan', backref='book', lazy=True)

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
    password_hash = db.Column(db.String(256), nullable=False)
    join_date = db.Column(db.DateTime, default=datetime.utcnow)
    loans = db.relationship('Loan', backref='member', lazy=True)
    event_passes = db.relationship('EventPass', backref='member', lazy=True)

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
    return_date = db.Column(db.DateTime, nullable=True) # Null if not returned

    def to_dict(self):
        return {
            'id': self.id,
            'book_id': self.book_id,
            'book_title': self.book.title,
            'member_id': self.member_id,
            'member_name': self.member.name,
            'issue_date': self.issue_date.isoformat(),
            'due_date': self.due_date.isoformat(),
            'return_date': self.return_date.isoformat() if self.return_date else None
        }

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    date = db.Column(db.DateTime, nullable=False)
    passes = db.relationship('EventPass', backref='event', lazy=True)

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
    pass_token = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    issued_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='Valid') # Valid, Used, Cancelled

    def to_dict(self):
        return {
            'id': self.id,
            'event_id': self.event_id,
            'event_name': self.event.name,
            'member_id': self.member_id,
            'member_name': self.member.name,
            'member_email': self.member.email,
            'pass_token': self.pass_token,
            'status': self.status
        }

# --- Frontend Routes ---

@app.route('/')
def index():
    """Serves the main admin dashboard (index.html)."""
    return render_template('index.html')

@app.route('/verify')
def verify_page():
    """Serves the QR code verification page."""
    return render_template('verify.html')


# --- Book API ---

@app.route('/api/books', methods=['POST'])
def add_book():
    data = request.json
    if not data or not data.get('isbn') or not data.get('title') or not data.get('author'):
        return jsonify({'error': 'Missing required fields (isbn, title, author)'}), 400
    
    if Book.query.filter_by(isbn=data['isbn']).first():
        return jsonify({'error': 'Book with this ISBN already exists'}), 409

    new_book = Book(
        isbn=data['isbn'],
        title=data['title'],
        author=data['author']
    )
    db.session.add(new_book)
    db.session.commit()
    return jsonify(new_book.to_dict()), 201

@app.route('/api/books', methods=['GET'])
def get_books():
    books = Book.query.all()
    return jsonify([book.to_dict() for book in books])

@app.route('/api/books/<int:id>', methods=['GET'])
def get_book(id):
    book = db.session.get(Book, id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404
    return jsonify(book.to_dict())

@app.route('/api/books/<int:id>', methods=['PUT'])
def update_book(id):
    book = db.session.get(Book, id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404
    
    data = request.json
    if 'isbn' in data:
        # Check for duplicate ISBN if it's being changed
        if data['isbn'] != book.isbn and Book.query.filter_by(isbn=data['isbn']).first():
             return jsonify({'error': 'Book with this ISBN already exists'}), 409
        book.isbn = data['isbn']
    
    book.title = data.get('title', book.title)
    book.author = data.get('author', book.author)
    book.status = data.get('status', book.status) # Allows updating status (e.g., 'Available')
    
    db.session.commit()
    return jsonify(book.to_dict())

@app.route('/api/books/<int:id>', methods=['DELETE'])
def delete_book(id):
    book = db.session.get(Book, id)
    if not book:
        return jsonify({'error': 'Book not found'}), 404
    
    # Prevent deletion if book is on loan
    if book.status == 'On Loan':
        return jsonify({'error': 'Cannot delete a book that is currently on loan'}), 400

    db.session.delete(book)
    db.session.commit()
    return jsonify({'message': 'Book deleted successfully'})

# --- Member Management API ---

@app.route('/api/members', methods=['POST'])
def add_member():
    data = request.json
    if not data or not data.get('email') or not data.get('name') or not data.get('password'):
        return jsonify({'error': 'Missing required fields (name, email, password)'}), 400
    
    if Member.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'Member with this email already exists'}), 409

    new_member = Member(
        name=data['name'],
        email=data['email']
    )
    new_member.set_password(data['password'])
    db.session.add(new_member)
    db.session.commit()
    return jsonify(new_member.to_dict()), 201

@app.route('/api/members', methods=['GET'])
def get_members():
    members = Member.query.all()
    return jsonify([member.to_dict() for member in members])

@app.route('/api/members/<int:id>', methods=['GET'])
def get_member(id):
    member = db.session.get(Member, id)
    if not member:
        return jsonify({'error': 'Member not found'}), 404
    return jsonify(member.to_dict())

@app.route('/api/members/<int:id>', methods=['PUT'])
def update_member(id):
    member = db.session.get(Member, id)
    if not member:
        return jsonify({'error': 'Member not found'}), 404
    
    data = request.json
    if 'email' in data:
        if data['email'] != member.email and Member.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Member with this email already exists'}), 409
        member.email = data['email']

    member.name = data.get('name', member.name)
    # Note: Password changes should have a separate, dedicated endpoint
    
    db.session.commit()
    return jsonify(member.to_dict())

@app.route('/api/members/<int:id>', methods=['DELETE'])
def delete_member(id):
    member = db.session.get(Member, id)
    if not member:
        return jsonify({'error': 'Member not found'}), 404
    
    # Check for outstanding loans
    if Loan.query.filter_by(member_id=id, return_date=None).first():
        return jsonify({'error': 'Cannot delete member with outstanding loans'}), 400

    db.session.delete(member)
    db.session.commit()
    return jsonify({'message': 'Member deleted successfully'})

# --- Circulation (Loan) API ---

@app.route('/api/loans/issue', methods=['POST'])
def issue_book():
    data = request.json
    book_id = data.get('book_id')
    member_id = data.get('member_id')

    if not book_id or not member_id:
        return jsonify({'error': 'Missing book_id or member_id'}), 400
    
    book = db.session.get(Book, book_id)
    member = db.session.get(Member, member_id)

    if not book:
        return jsonify({'error': 'Book not found'}), 404
    if not member:
        return jsonify({'error': 'Member not found'}), 404
    
    if book.status == 'On Loan':
        return jsonify({'error': 'Book is already on loan'}), 400
    
    # Create new loan
    new_loan = Loan(book_id=book_id, member_id=member_id)
    # Update book status
    book.status = 'On Loan'
    
    db.session.add(new_loan)
    db.session.commit()
    return jsonify(new_loan.to_dict()), 201

@app.route('/api/loans/return', methods=['POST'])
def return_book():
    data = request.json
    # We accept 'loan_id' but for simplicity, the frontend sends 'book_id' as 'loan_id'
    # A more robust system would use the actual loan_id
    loan_id_or_book_id = data.get('loan_id') 
    if not loan_id_or_book_id:
        return jsonify({'error': 'Missing loan_id or book_id'}), 400

    # Find the active loan by book_id (as per frontend implementation)
    loan = Loan.query.filter_by(book_id=loan_id_or_book_id, return_date=None).first()

    if not loan:
        # Fallback: maybe it was the actual loan_id
        loan = db.session.get(Loan, loan_id_or_book_id)
        if not loan or loan.return_date is not None:
             return jsonify({'error': 'No active loan found for this ID'}), 404

    book = loan.book
    if not book:
         return jsonify({'error': 'Book associated with loan not found'}), 404

    # Update loan and book status
    loan.return_date = datetime.utcnow()
    book.status = 'Available'
    
    db.session.commit()
    return jsonify({'message': 'Book returned successfully', 'loan': loan.to_dict()})

@app.route('/api/loans', methods=['GET'])
def get_active_loans():
    """Returns all loans that have not been returned."""
    loans = Loan.query.filter_by(return_date=None).all()
    return jsonify([loan.to_dict() for loan in loans])

# --- Event & Pass API ---

@app.route('/api/events', methods=['POST'])
def create_event():
    data = request.json
    if not data or not data.get('name') or not data.get('date'):
        return jsonify({'error': 'Missing event name or date'}), 400
    
    try:
        # We need to handle date-only string.
        # The frontend sends YYYY-MM-DD
        event_date = datetime.strptime(data['date'], '%Y-%m-%d')
    except ValueError:
        return jsonify({'error': 'Invalid date format. Use YYYY-MM-DD'}), 400

    new_event = Event(name=data['name'], date=event_date)
    db.session.add(new_event)
    db.session.commit()
    return jsonify(new_event.to_dict()), 201

@app.route('/api/events', methods=['GET'])
def get_events():
    events = Event.query.order_by(Event.date.desc()).all()
    return jsonify([event.to_dict() for event in events])

@app.route('/api/events/<int:event_id>/register', methods=['POST'])
def register_for_event(event_id):
    data = request.json
    member_id = data.get('member_id')

    if not member_id:
        return jsonify({'error': 'Missing member_id'}), 400
    
    event = db.session.get(Event, event_id)
    member = db.session.get(Member, member_id)

    if not event:
        return jsonify({'error': 'Event not found'}), 404
    if not member:
        return jsonify({'error': 'Member not found'}), 404
    
    # Check if already registered
    existing_pass = EventPass.query.filter_by(event_id=event_id, member_id=member_id).first()
    if existing_pass:
        return jsonify({'error': 'Member already registered for this event'}), 409
    
    new_pass = EventPass(event_id=event_id, member_id=member_id)
    db.session.add(new_pass)
    db.session.commit()
    
    return jsonify({
        'message': 'Registration successful',
        'pass_token': new_pass.pass_token,
        'member_name': member.name,
        'event_name': event.name
    }), 201

@app.route('/api/events/<int:event_id>/registrations', methods=['GET'])
def get_event_registrations(event_id):
    event = db.session.get(Event, event_id)
    if not event:
        return jsonify({'error': 'Event not found'}), 404
    
    passes = EventPass.query.filter_by(event_id=event_id).all()
    return jsonify([p.to_dict() for p in passes])

# --- QR Code Verification API ---

@app.route('/api/verify_pass', methods=['POST'])
def verify_pass():
    data = request.json
    token = data.get('token')
    if not token:
        return jsonify({'error': 'No token provided'}), 400
    
    event_pass = EventPass.query.filter_by(pass_token=token).first()
    
    if not event_pass:
        return jsonify({
            'success': False,
            'message': 'Invalid Pass. Token not found.'
        }), 404
    
    if event_pass.status == 'Used':
        return jsonify({
            'success': False,
            'message': 'Pass Already Used.',
            'member_name': event_pass.member.name,
            'event_name': event_pass.event.name,
            'status': event_pass.status
        }), 409

    if event_pass.status != 'Valid':
        return jsonify({
            'success': False,
            'message': f'Pass is not valid (Status: {event_pass.status}).',
            'member_name': event_pass.member.name,
            'event_name': event_pass.event.name,
            'status': event_pass.status
        }), 400
    
    # Mark as used
    event_pass.status = 'Used'
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Verification Successful. Pass marked as used.',
        'member_name': event_pass.member.name,
        'event_name': event_pass.event.name,
        'status': event_pass.status
    })

# --- Run the App ---
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')

