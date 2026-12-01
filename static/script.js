// ĐĂNG NHẬP

const loginForm = document.getElementById("loginForm");

if (loginForm) {
    loginForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const username = document.getElementById("username").value.trim();
        const password = document.getElementById("password").value;
        const message = document.getElementById("loginMessage");

        message.style.color = "#555";
        message.textContent = "Đang kiểm tra tài khoản...";

        try {
            const response = await fetch("/api/login", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    username: username,
                    password: password
                })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Đăng nhập thất bại.");
            }

            message.style.color = "green";
            message.textContent = "Đăng nhập thành công!";

            setTimeout(function () {
                window.location.href = "/dashboard";
            }, 500);

        } catch (error) {
            message.style.color = "red";
            message.textContent = error.message || "Không thể kết nối máy chủ.";
        }
    });
}

// QUÊN MẬT KHẨU


const forgotForm = document.getElementById("forgotPasswordForm");

if (forgotForm) {
    forgotForm.addEventListener("submit", function (event) {
        event.preventDefault();

        const username = document.getElementById("resetUsername").value.trim();
        const newPassword = document.getElementById("newPassword").value;
        const confirmPassword = document.getElementById("confirmPassword").value;
        const message = document.getElementById("resetMessage");

        if (username !== "admin") {
            message.style.color = "red";
            message.textContent = "Không tìm thấy tài khoản demo này!";
            return;
        }

        if (newPassword.length < 6) {
            message.style.color = "red";
            message.textContent = "Mật khẩu phải có ít nhất 6 ký tự!";
            return;
        }

        if (newPassword !== confirmPassword) {
            message.style.color = "red";
            message.textContent = "Hai mật khẩu không khớp!";
            return;
        }

        sessionStorage.setItem("demoPassword", newPassword);

        message.style.color = "green";
        message.textContent = "Đặt lại mật khẩu thành công! Đang chuyển về đăng nhập...";

        setTimeout(function () {
            window.location.href = "/";
        }, 1200);
    });
}


// DỮ LIỆU TRỢ LÝ BREASTCARE


const chatbotAnswers = [
    {
        keywords: ["ung thư vú là gì", "bệnh ung thư vú", "hình thành"],
        answer: `Ung thư vú là bệnh xảy ra khi một số tế bào trong mô vú phát triển và phân chia bất thường, mất kiểm soát.

Bệnh có thể bắt đầu từ các tế bào trong ống dẫn sữa hoặc tiểu thùy của tuyến vú.

Mỗi trường hợp có đặc điểm và mức độ bệnh khác nhau, vì vậy cần được nhân viên y tế đánh giá.`
    },

    {
        keywords: ["yếu tố nguy cơ", "nguyên nhân", "nguy cơ mắc", "di truyền"],
        answer: `Một số yếu tố có thể làm tăng nguy cơ ung thư vú gồm:

• Tuổi tác.
• Tiền sử gia đình mắc ung thư vú.
• Một số biến đổi gen di truyền.
• Tiền sử mắc một số bệnh lý ở vú.
• Một số yếu tố nội tiết và lối sống.

Có yếu tố nguy cơ không có nghĩa là chắc chắn mắc bệnh.`
    },

    {
        keywords: ["dấu hiệu", "nhận biết", "bất thường ở vú", "thay đổi ở vú"],
        answer: `Một số thay đổi cần chú ý gồm:

• Xuất hiện khối bất thường ở vú hoặc vùng nách.
• Thay đổi hình dạng hoặc kích thước vú.
• Da vùng vú thay đổi bất thường.
• Núm vú thay đổi hoặc tiết dịch bất thường.

Những biểu hiện này không đồng nghĩa chắc chắn là ung thư. Nếu nhận thấy thay đổi mới xuất hiện, bạn nên trao đổi với nhân viên y tế.`
    },

    {
        keywords: ["nam giới", "đàn ông", "con trai"],
        answer: `Có nhé! Nam giới cũng có thể mắc ung thư vú, mặc dù bệnh ít gặp hơn nhiều so với nữ giới.

Nếu nam giới nhận thấy khối bất thường ở vùng ngực, thay đổi núm vú hoặc có biểu hiện đáng lo ngại, nên đến cơ sở y tế để được kiểm tra.`
    },

    {
        keywords: ["u lành tính", "u ác tính", "khối u", "lành tính", "ác tính"],
        answer: `U lành tính và u ác tính có sự khác biệt:

• U lành tính: Không phải ung thư và thường không xâm lấn các mô khác.
• U ác tính: Là ung thư, có khả năng xâm lấn mô xung quanh và lan đến cơ quan khác.

Không thể xác định một khối u là lành tính hay ác tính chỉ bằng cách sờ hoặc quan sát. Cần thăm khám và thực hiện xét nghiệm phù hợp.`
    },

    {
        keywords: ["tầm soát", "sàng lọc", "khi nào nên khám", "chụp nhũ ảnh"],
        answer: `Tầm soát ung thư vú là việc kiểm tra nhằm phát hiện những dấu hiệu bệnh ở người chưa có triệu chứng.

Một số phương pháp có thể được sử dụng gồm chụp nhũ ảnh và các phương pháp kiểm tra phù hợp khác.

Thời điểm và phương pháp tầm soát phụ thuộc vào độ tuổi, tiền sử gia đình và nguy cơ cá nhân. Bạn nên trao đổi với nhân viên y tế để được tư vấn lịch phù hợp.`
    },

    {
        keywords: ["chế độ ăn", "ăn uống", "thực phẩm", "dinh dưỡng"],
        answer: `Để duy trì sức khỏe, bạn có thể xây dựng chế độ ăn uống cân bằng:

• Ăn đa dạng rau xanh và trái cây.
• Bổ sung các loại ngũ cốc nguyên hạt.
• Lựa chọn nguồn protein phù hợp.
• Uống đủ nước.
• Hạn chế thực phẩm chế biến sẵn và đồ uống nhiều đường.

Không có một loại thực phẩm riêng lẻ nào có thể đảm bảo ngăn ngừa ung thư vú.`
    },

    {
        keywords: ["thể dục", "vận động", "hoạt động thể chất", "tập luyện", "tập thể dục"],
        answer: `Vận động thường xuyên giúp duy trì sức khỏe thể chất và tinh thần.

Một số hoạt động bạn có thể lựa chọn:

• Đi bộ.
• Đạp xe.
• Bơi lội.
• Tập yoga.
• Khiêu vũ hoặc các hoạt động thể thao phù hợp.

Hãy lựa chọn hoạt động phù hợp với thể trạng và duy trì đều đặn.`
    },

    {
        keywords: ["thói quen sinh hoạt", "sinh hoạt lành mạnh", "lối sống", "chăm sóc tuyến vú"],
        answer: `Một số thói quen tốt bạn có thể duy trì:

• Ăn uống cân bằng.
• Vận động thường xuyên.
• Ngủ đủ giấc.
• Hạn chế hoặc tránh đồ uống có cồn.
• Không hút thuốc.
• Quan tâm đến những thay đổi bất thường của cơ thể.
• Thực hiện tầm soát theo tư vấn y tế phù hợp.

Lối sống lành mạnh giúp hỗ trợ sức khỏe tổng thể nhưng không thể đảm bảo phòng tránh hoàn toàn ung thư vú.`
    },

    {
        keywords: ["nên làm gì", "phát hiện bất thường", "đi khám", "kết quả bất thường"],
        answer: `Nếu phát hiện thay đổi bất thường ở vú, bạn nên:

1. Bình tĩnh và không tự kết luận mình mắc ung thư.
2. Đến cơ sở y tế để được thăm khám.
3. Trao đổi với nhân viên y tế về những thay đổi đã nhận thấy.
4. Thực hiện các kiểm tra bổ sung nếu được chỉ định.

Việc thăm khám giúp xác định nguyên nhân và lựa chọn hướng xử lý phù hợp.`
    }
];



// TÌM CÂU TRẢ LỜI


function normalizeText(text) {
    return text
        .toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/g, "d")
        .replace(/[^\w\s]/g, " ")
        .replace(/\s+/g, " ")
        .trim();
}

function getChatbotAnswer(question) {
    const normalizedQuestion = normalizeText(question);

    for (const item of chatbotAnswers) {
        const matched = item.keywords.some(keyword => {
            return normalizedQuestion.includes(normalizeText(keyword));
        });

        if (matched) {
            return item.answer;
        }
    }

    return `Xin lỗi, mình chưa tìm thấy câu trả lời phù hợp cho câu hỏi này.

Bạn có thể thử hỏi về:
• Kiến thức ung thư vú.
• Yếu tố nguy cơ và dấu hiệu cần chú ý.
• Tầm soát ung thư vú.
• Chế độ ăn uống và vận động lành mạnh.

Bạn cũng nên tham khảo ý kiến nhân viên y tế đối với các vấn đề sức khỏe cá nhân nhé!`;
}



// HIỂN THỊ TIN NHẮN


const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatMessages = document.getElementById("chatMessages");

function addChatMessage(message, type) {
    const messageBox = document.createElement("div");
    messageBox.className = "chat-message " + type;

    const avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.textContent = type === "bot-message" ? "♡" : "☻";

    const content = document.createElement("div");
    content.className = "message-content";

    // Dùng textContent để hiển thị nội dung an toàn
    content.textContent = message;

    messageBox.appendChild(avatar);
    messageBox.appendChild(content);

    chatMessages.appendChild(messageBox);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}



// GỬI CÂU HỎI

function sendChatMessage(question) {
    if (!chatMessages || !question.trim()) {
        return;
    }

    addChatMessage(question, "user-message");

    const answer = getChatbotAnswer(question);

    addChatMessage(answer, "bot-message");
}

if (chatForm && chatInput && chatMessages) {
    chatForm.addEventListener("submit", function (event) {
        event.preventDefault();

        const question = chatInput.value.trim();

        if (!question) {
            return;
        }

        sendChatMessage(question);
        chatInput.value = "";
        chatInput.focus();
    });
}



// NHẤN VÀO 10 CÂU HỎI GỢI Ý


const questionButtons = document.querySelectorAll(".question-item");

questionButtons.forEach(function (button) {
    button.addEventListener("click", function () {
        sendChatMessage(button.textContent.trim());
    });
});

// ======================================================
// ĐĂNG KÝ TÀI KHOẢN
// ======================================================

const registerForm = document.getElementById("registerForm");

if (registerForm) {
    registerForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const username = document.getElementById("regUsername").value.trim();
        const password = document.getElementById("regPassword").value;
        const confirmPassword = document.getElementById("confirmPassword").value;
        const message = document.getElementById("registerMessage");

        if (!username || !password || !confirmPassword) {
            message.style.color = "red";
            message.textContent = "Vui lòng nhập đầy đủ thông tin.";
            return;
        }

        if (username.length < 3) {
            message.style.color = "red";
            message.textContent = "Tên đăng nhập phải có ít nhất 3 ký tự.";
            return;
        }

        if (password.length < 6) {
            message.style.color = "red";
            message.textContent = "Mật khẩu phải có ít nhất 6 ký tự.";
            return;
        }

        if (password !== confirmPassword) {
            message.style.color = "red";
            message.textContent = "Mật khẩu xác nhận không khớp.";
            return;
        }

        message.style.color = "#555";
        message.textContent = "Đang tạo tài khoản...";

        try {
            const response = await fetch("/api/register", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    username: username,
                    password: password
                })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Đăng ký thất bại.");
            }

            message.style.color = "green";
            message.textContent = "Đăng ký thành công! Đang chuyển đến đăng nhập...";

            registerForm.reset();

            setTimeout(function () {
                window.location.href = "/";
            }, 1200);

        } catch (error) {
            message.style.color = "red";
            message.textContent = error.message || "Không thể kết nối máy chủ.";
        }
    });
}
