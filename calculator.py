def add(x, y):
    """Add two numbers"""
    return x + y

def subtract(x, y):
    """Subtract two numbers"""
    return x - y

def multiply(x, y):
    """Multiply two numbers"""
    return x * y

def divide(x, y):
    """Divide two numbers"""
    if y == 0:
        return "Error: Cannot divide by zero"
    return x / y

def calculator():
    """Main calculator function"""
    print("Simple Python Calculator")
    print("=" * 25)
    print("Operations:")
    print("1. Addition (+)")
    print("2. Subtraction (-)")
    print("3. Multiplication (*)")
    print("4. Division (/)")
    print("5. Exit")
    print("=" * 25)
    
    while True:
        try:
            choice = input("\nSelect operation (1-5): ")
            
            if choice == '5':
                print("Thank you for using the calculator!")
                break
            
            if choice in ['1', '2', '3', '4']:
                num1 = float(input("Enter first number: "))
                num2 = float(input("Enter second number: "))
                
                if choice == '1':
                    result = add(num1, num2)
                    print(f"{num1} + {num2} = {result}")
                
                elif choice == '2':
                    result = subtract(num1, num2)
                    print(f"{num1} - {num2} = {result}")
                
                elif choice == '3':
                    result = multiply(num1, num2)
                    print(f"{num1} * {num2} = {result}")
                
                elif choice == '4':
                    result = divide(num1, num2)
                    if isinstance(result, str):
                        print(result)
                    else:
                        print(f"{num1} / {num2} = {result}")
            
            else:
                print("Invalid input! Please select a number between 1-5.")
        
        except ValueError:
            print("Invalid input! Please enter valid numbers.")
        except KeyboardInterrupt:
            print("\nCalculator closed.")
            break

if __name__ == "__main__":
    calculator()