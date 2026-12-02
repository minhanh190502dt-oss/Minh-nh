# -*- coding: utf-8 -*-
"""Kịch bản phim: lời thuyết minh theo từng phân cảnh.

Mỗi phân cảnh gồm danh sách câu thuyết minh (hiển thị phụ đề đúng như viết).
Hàm tts_text() chuẩn hóa số/ký hiệu sang chữ để máy đọc chính xác.
"""

TITLE = "BÁC HỒ VỚI TINH THẦN TỰ HỌC"
SUBTITLE = "Từ tấm gương của Người đến khát vọng làm chủ kỷ nguyên số"
UNIT = "VIỆN KIỂM SÁT NHÂN DÂN KHU VỰC 12 – ĐỒNG THÁP"
CLOSING = "NOI GƯƠNG BÁC – TỰ HỌC SUỐT ĐỜI – LÀM CHỦ KỶ NGUYÊN SỐ"

SCENES = [
    {
        "id": 1,
        "name": "Mở đầu – Ngọn đuốc tri thức",
        "lead_in": 4.5,   # giây hình/nhạc trước khi lời đọc bắt đầu (tiêu đề phim)
        "tail": 1.2,
        "lines": [
            "Có những giá trị vượt qua giới hạn của thời gian, có những tấm gương mãi mãi soi đường cho các thế hệ hôm nay và mai sau.",
            "Chủ tịch Hồ Chí Minh – vị lãnh tụ kính yêu của dân tộc Việt Nam – không chỉ là tấm gương sáng về đạo đức, nhân cách, mà còn là biểu tượng cao đẹp của tinh thần tự học, học tập suốt đời.",
            "Trong kỷ nguyên số, khi khoa học công nghệ và trí tuệ nhân tạo đang làm thay đổi mạnh mẽ mọi mặt của đời sống, nhìn lại hành trình tự học của Người, chúng ta càng thấm thía giá trị của tri thức và ý chí vươn lên.",
        ],
    },
    {
        "id": 2,
        "name": "Hành trình tự học của Bác Hồ",
        "lead_in": 1.0,
        "tail": 1.0,
        "lines": [
            "Mùa hè năm 1911, người thanh niên Nguyễn Tất Thành rời Tổ quốc, bắt đầu hành trình tìm con đường cứu nước, cứu dân.",
            "Đặt chân lên đất Pháp, Người nhận thấy tiếng Pháp là trở ngại lớn nhất trên con đường thực hiện hoài bão của mình.",
            "Không có điều kiện học tập đầy đủ, không có thầy dạy thường xuyên, Người đã tự tìm cho mình một phương pháp học tập riêng.",
            "Ngay trên chuyến tàu sang Pháp, mỗi khi rảnh rỗi, Người tìm đến những người lính trẻ để học đọc, học viết tiếng Pháp.",
            "Muốn biết một đồ vật được gọi như thế nào, Người chỉ tay hỏi.",
            "Mỗi tối sau giờ làm việc, Người lại ghi chép những từ mới và ghép thành câu để thực hành.",
            "Từ những từ đơn giản, Người tập viết thành câu, thành đoạn, rồi thành những bài viết dài.",
            "Điều đáng quý không chỉ là ý chí học tập, mà còn là tinh thần cầu thị, không ngại sai, không sợ khó, luôn kiên trì sửa chữa để tiến bộ.",
        ],
    },
    {
        "id": 3,
        "name": "Thành quả của sự kiên trì",
        "lead_in": 1.0,
        "tail": 1.0,
        "lines": [
            "Đối với Bác, học không chỉ để biết, mà học còn để hành động, để phụng sự lý tưởng cao đẹp.",
            "Người thường xuyên đọc sách, viết báo, rèn luyện ngôn ngữ và tiếp thu những kiến thức mới.",
            "Bác từng gửi bài đến các tòa soạn báo và mong muốn được sửa lỗi tiếng Pháp.",
            "Sau mỗi lần bài viết được góp ý, Người lại cẩn thận xem xét, viết đi viết lại, rút kinh nghiệm cho những lần sau.",
            "Nhờ sự kiên trì ấy, đến năm 1922, Người trở thành chủ bút báo Người cùng khổ, một tờ báo được thể hiện bằng ba thứ tiếng.",
            "Từ một người chưa thành thạo tiếng Pháp, bằng ý chí và phương pháp tự học khoa học, Người đã vươn lên làm chủ ngôn ngữ, tri thức và công việc của mình.",
            "Đó chính là sức mạnh kỳ diệu của tinh thần tự học.",
        ],
    },
    {
        "id": 4,
        "name": "Từ tinh thần tự học đến kỷ nguyên số",
        "lead_in": 1.4,
        "tail": 1.0,
        "lines": [
            "Ngày nay, nhân loại đang bước vào một giai đoạn phát triển mới – kỷ nguyên số.",
            "Khoa học công nghệ, chuyển đổi số và trí tuệ nhân tạo đang mở ra những cơ hội chưa từng có trong học tập, nghiên cứu và công việc.",
            "Nếu trước đây, Bác phải chắt chiu từng trang sách, từng từ mới để học tập, thì ngày nay, tri thức của nhân loại đã được kết nối rộng khắp qua Internet và các nền tảng số.",
            "Nhưng công nghệ dù hiện đại đến đâu cũng không thể thay thế ý chí học tập, tinh thần trách nhiệm và sự nỗ lực của mỗi con người.",
            "Công nghệ chỉ thực sự phát huy giá trị khi người sử dụng có kiến thức, có bản lĩnh và biết vận dụng đúng đắn vào thực tiễn.",
        ],
    },
    {
        "id": 5,
        "name": "Người cán bộ Kiểm sát trong kỷ nguyên số",
        "lead_in": 1.2,
        "tail": 1.0,
        "lines": [
            "Đối với ngành Kiểm sát nhân dân, yêu cầu chuyển đổi số đặt ra những nhiệm vụ và đòi hỏi mới đối với mỗi cán bộ, Kiểm sát viên.",
            "Chúng ta không thể chỉ bằng lòng với những kiến thức và kỹ năng đã có, mà phải thường xuyên học tập, cập nhật kiến thức pháp luật, rèn luyện chuyên môn nghiệp vụ và nâng cao khả năng ứng dụng công nghệ.",
            "Mỗi cán bộ, Kiểm sát viên cần chủ động làm quen, sử dụng thành thạo các phần mềm nghiệp vụ của ngành; tích cực nghiên cứu, khai thác các nền tảng số và ứng dụng trí tuệ nhân tạo để hỗ trợ công việc.",
            "Tuy nhiên, việc ứng dụng công nghệ phải luôn gắn liền với yêu cầu bảo mật thông tin, bảo vệ bí mật công tác, kiểm chứng tính chính xác của dữ liệu và bảo đảm trách nhiệm của người tiến hành tố tụng.",
            "Đặc biệt, hãy bắt đầu từ những việc mình chưa thạo, những kỹ năng mình chưa giỏi; tự học để làm chủ công việc, tiến tới có thể chia sẻ kinh nghiệm và hướng dẫn lại đồng nghiệp.",
            "Bởi tự học không chỉ là cách nâng cao trình độ chuyên môn, mà còn là biểu hiện của tinh thần trách nhiệm, lòng tự trọng và ý thức phụng sự nhân dân của người cán bộ Kiểm sát.",
        ],
    },
    {
        "id": 6,
        "name": "Kết thúc – Tiếp bước theo gương Bác",
        "lead_in": 1.0,
        "tail": 11.0,  # cảnh kết: ảnh tập thể đơn vị + dòng chữ kết phim
        "lines": [
            "Hơn một thế kỷ đã trôi qua, nhưng tấm gương tự học của Chủ tịch Hồ Chí Minh vẫn còn nguyên giá trị.",
            "Học tập theo Bác, mỗi cán bộ, Kiểm sát viên hôm nay hãy không ngừng học tập, đổi mới tư duy, làm chủ tri thức và công nghệ.",
            "Hãy biến tinh thần tự học thành hành động cụ thể, biến tri thức thành năng lực, biến công nghệ thành công cụ phục vụ công việc, góp phần xây dựng ngành Kiểm sát nhân dân ngày càng chuyên nghiệp, hiện đại, đáp ứng yêu cầu nhiệm vụ trong tình hình mới.",
            "Học tập theo gương Bác – Làm chủ tri thức – Làm chủ công nghệ – Tận tụy phụng sự Tổ quốc, phục vụ nhân dân!",
        ],
    },
]

_REPL = [
    ("1911", "một nghìn chín trăm mười một"),
    ("1922", "một nghìn chín trăm hai mươi hai"),
    ("Internet", "in tơ nét"),
]


def tts_text(s: str) -> str:
    for a, b in _REPL:
        s = s.replace(a, b)
    return s
