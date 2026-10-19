-- MySQL dump 10.13  Distrib 8.0.34, for Win64 (x86_64)
--
-- Host: localhost    Database: hl_course
-- ------------------------------------------------------
-- Server version	8.0.34

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `accounts_user`
--

DROP TABLE IF EXISTS `accounts_user`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `accounts_user` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `password` varchar(128) COLLATE utf8mb4_unicode_ci NOT NULL,
  `last_login` datetime(6) DEFAULT NULL,
  `is_superuser` tinyint(1) NOT NULL,
  `username` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `first_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `last_name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  `email` varchar(254) COLLATE utf8mb4_unicode_ci NOT NULL,
  `is_staff` tinyint(1) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `date_joined` datetime(6) NOT NULL,
  `role` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `accounts_user`
--

LOCK TABLES `accounts_user` WRITE;
/*!40000 ALTER TABLE `accounts_user` DISABLE KEYS */;
INSERT INTO `accounts_user` VALUES (1,'pbkdf2_sha256$1000000$8FoNUjpJMVT6sI2QdmNd2P$I78SJPkWYkkLNe8BJN//ppKN4xfN5LoSJbT2wj3SIYM=','2026-10-13 19:26:21.950963',1,'Admin','','','Admin@gmail.com',1,1,'2026-09-14 19:11:27.847142','admin'),(2,'pbkdf2_sha256$1000000$2LIyO7et4JZ5Lyiabtl7uE$EuopqDkWcEscvMTRhPePu0Ny9AvzNZ0BrU+w96hKKO8=','2026-09-28 19:40:15.763472',0,'lien1','liên 1','Nguyễn Hữu','lien1@gmail.com',0,1,'2026-09-14 20:11:45.053437','student'),(3,'pbkdf2_sha256$1000000$0J9OUaewOUqFegy2xaZgWG$C7Qn4pKC3TCFeljODPCsgeZj56FZrxdHSS0MNXpqSMY=','2026-10-08 20:05:52.522186',0,'giangvien1','huy','Trương Minh','giangvien1@gmail.com',0,1,'2026-09-14 20:52:15.399657','teacher'),(4,'pbkdf2_sha256$1000000$ih6nznWcHtCdSRbFe7ibrS$THRIeTx8Rd/OFUQD6p3VST84pUiHZfwb3LxfKalvmGw=','2026-10-08 20:06:28.136068',0,'student2','liên 2','Nguyễn Hữu','lien2@gmail.com',0,1,'2026-09-14 22:19:58.000000','student'),(5,'pbkdf2_sha256$1000000$any4teVTiciB5ViZtm7Phx$7jYfrkZX47ocudAmC5/t1CYhGbLdNn2mUXwYgBmRlzM=','2026-09-15 19:07:41.875398',0,'giangvien2','huy 2','Trương Minh','giangvien2@gmail.com',0,1,'2026-09-15 18:59:39.000000','teacher'),(6,'pbkdf2_sha256$1000000$grRrzdp3Np9E9kEEpzMlb8$wCLCl9DtZt3iepWtd+n412goZ3oaeYc50f9xmGfnCEI=','2026-09-28 04:57:42.345052',0,'student3','','','',0,1,'2026-09-15 21:00:10.000000','student'),(7,'pbkdf2_sha256$1000000$gmjjXMnCLVkQwlioi9Gyzd$RC/YP00yayDxkqUAEuD09FO0qMNfuyJmMp1xzwwAnmg=','2026-10-01 02:29:44.094863',0,'student4','','','',0,1,'2026-09-15 21:24:02.000000','student'),(8,'pbkdf2_sha256$1000000$SXc0xhFkCyv5BBCQ4egaqg$qMQBn0zTn+JqYSVYtxZ/qv9J1Z8WdFBUJLYsaClR5oA=','2026-09-28 19:34:38.483053',0,'student5','','','',0,1,'2026-09-15 21:46:31.000000','student'),(9,'pbkdf2_sha256$1000000$3tPdqfyRPMiVoxfek2SqiB$U7H4au7RvaDlZs7ENMo6/gqLXUFvpRjvPKAQW/KTPjQ=',NULL,0,'giangvien3','','','',0,1,'2026-09-16 07:42:35.000000','teacher'),(10,'pbkdf2_sha256$1000000$MUWTVujNQMc7Tczi8uzDVC$JeG4PmEMO8zr34sk1ohzrRffs4Y1JenSyJ/5P53VhSc=','2026-10-01 02:34:49.496290',0,'Sv1','lien','nguyễn','Sv1@gmail.com',0,1,'2026-10-01 02:34:49.110956','student');
/*!40000 ALTER TABLE `accounts_user` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `accounts_user_groups`
--

DROP TABLE IF EXISTS `accounts_user_groups`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `accounts_user_groups` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `group_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `accounts_user_groups_user_id_group_id_59c0b32f_uniq` (`user_id`,`group_id`),
  KEY `accounts_user_groups_group_id_bd11a704_fk_auth_group_id` (`group_id`),
  CONSTRAINT `accounts_user_groups_group_id_bd11a704_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`),
  CONSTRAINT `accounts_user_groups_user_id_52b62117_fk_accounts_user_id` FOREIGN KEY (`user_id`) REFERENCES `accounts_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `accounts_user_groups`
--

LOCK TABLES `accounts_user_groups` WRITE;
/*!40000 ALTER TABLE `accounts_user_groups` DISABLE KEYS */;
/*!40000 ALTER TABLE `accounts_user_groups` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `accounts_user_user_permissions`
--

DROP TABLE IF EXISTS `accounts_user_user_permissions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `accounts_user_user_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` bigint NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `accounts_user_user_permi_user_id_permission_id_2ab516c2_uniq` (`user_id`,`permission_id`),
  KEY `accounts_user_user_p_permission_id_113bb443_fk_auth_perm` (`permission_id`),
  CONSTRAINT `accounts_user_user_p_permission_id_113bb443_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `accounts_user_user_p_user_id_e4f0a161_fk_accounts_` FOREIGN KEY (`user_id`) REFERENCES `accounts_user` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `accounts_user_user_permissions`
--

LOCK TABLES `accounts_user_user_permissions` WRITE;
/*!40000 ALTER TABLE `accounts_user_user_permissions` DISABLE KEYS */;
/*!40000 ALTER TABLE `accounts_user_user_permissions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `auth_group`
--

DROP TABLE IF EXISTS `auth_group`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_group` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(150) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `auth_group`
--

LOCK TABLES `auth_group` WRITE;
/*!40000 ALTER TABLE `auth_group` DISABLE KEYS */;
/*!40000 ALTER TABLE `auth_group` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `auth_group_permissions`
--

DROP TABLE IF EXISTS `auth_group_permissions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_group_permissions` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `group_id` int NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_group_permissions_group_id_permission_id_0cd325b0_uniq` (`group_id`,`permission_id`),
  KEY `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` (`permission_id`),
  CONSTRAINT `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`),
  CONSTRAINT `auth_group_permissions_group_id_b120cbf9_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `auth_group_permissions`
--

LOCK TABLES `auth_group_permissions` WRITE;
/*!40000 ALTER TABLE `auth_group_permissions` DISABLE KEYS */;
/*!40000 ALTER TABLE `auth_group_permissions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `auth_permission`
--

DROP TABLE IF EXISTS `auth_permission`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auth_permission` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `content_type_id` int NOT NULL,
  `codename` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `auth_permission_content_type_id_codename_01ab375a_uniq` (`content_type_id`,`codename`),
  CONSTRAINT `auth_permission_content_type_id_2f476e4b_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=65 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `auth_permission`
--

LOCK TABLES `auth_permission` WRITE;
/*!40000 ALTER TABLE `auth_permission` DISABLE KEYS */;
INSERT INTO `auth_permission` VALUES (1,'Can add log entry',1,'add_logentry'),(2,'Can change log entry',1,'change_logentry'),(3,'Can delete log entry',1,'delete_logentry'),(4,'Can view log entry',1,'view_logentry'),(5,'Can add permission',2,'add_permission'),(6,'Can change permission',2,'change_permission'),(7,'Can delete permission',2,'delete_permission'),(8,'Can view permission',2,'view_permission'),(9,'Can add group',3,'add_group'),(10,'Can change group',3,'change_group'),(11,'Can delete group',3,'delete_group'),(12,'Can view group',3,'view_group'),(13,'Can add content type',4,'add_contenttype'),(14,'Can change content type',4,'change_contenttype'),(15,'Can delete content type',4,'delete_contenttype'),(16,'Can view content type',4,'view_contenttype'),(17,'Can add session',5,'add_session'),(18,'Can change session',5,'change_session'),(19,'Can delete session',5,'delete_session'),(20,'Can view session',5,'view_session'),(21,'Can add user',6,'add_user'),(22,'Can change user',6,'change_user'),(23,'Can delete user',6,'delete_user'),(24,'Can view user',6,'view_user'),(25,'Can add course',7,'add_course'),(26,'Can change course',7,'change_course'),(27,'Can delete course',7,'delete_course'),(28,'Can view course',7,'view_course'),(29,'Can add enrollment',8,'add_enrollment'),(30,'Can change enrollment',8,'change_enrollment'),(31,'Can delete enrollment',8,'delete_enrollment'),(32,'Can view enrollment',8,'view_enrollment'),(33,'Can add payment',9,'add_payment'),(34,'Can change payment',9,'change_payment'),(35,'Can delete payment',9,'delete_payment'),(36,'Can view payment',9,'view_payment'),(37,'Can add course',10,'add_course'),(38,'Can change course',10,'change_course'),(39,'Can delete course',10,'delete_course'),(40,'Can view course',10,'view_course'),(41,'Can add enrollment',11,'add_enrollment'),(42,'Can change enrollment',11,'change_enrollment'),(43,'Can delete enrollment',11,'delete_enrollment'),(44,'Can view enrollment',11,'view_enrollment'),(45,'Can add payment',12,'add_payment'),(46,'Can change payment',12,'change_payment'),(47,'Can delete payment',12,'delete_payment'),(48,'Can view payment',12,'view_payment'),(49,'Can add schedule',13,'add_schedule'),(50,'Can change schedule',13,'change_schedule'),(51,'Can delete schedule',13,'delete_schedule'),(52,'Can view schedule',13,'view_schedule'),(53,'Can add course class',14,'add_courseclass'),(54,'Can change course class',14,'change_courseclass'),(55,'Can delete course class',14,'delete_courseclass'),(56,'Can view course class',14,'view_courseclass'),(57,'Can add notification',15,'add_notification'),(58,'Can change notification',15,'change_notification'),(59,'Can delete notification',15,'delete_notification'),(60,'Can view notification',15,'view_notification'),(61,'Can add giai đoạn đào tạo',16,'add_courseroadmap'),(62,'Can change giai đoạn đào tạo',16,'change_courseroadmap'),(63,'Can delete giai đoạn đào tạo',16,'delete_courseroadmap'),(64,'Can view giai đoạn đào tạo',16,'view_courseroadmap');
/*!40000 ALTER TABLE `auth_permission` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `courses_course`
--

DROP TABLE IF EXISTS `courses_course`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `courses_course` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `price` decimal(12,0) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `teacher_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `courses_course_teacher_id_846fa526_fk_accounts_user_id` (`teacher_id`),
  CONSTRAINT `courses_course_teacher_id_846fa526_fk_accounts_user_id` FOREIGN KEY (`teacher_id`) REFERENCES `accounts_user` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `courses_course`
--

LOCK TABLES `courses_course` WRITE;
/*!40000 ALTER TABLE `courses_course` DISABLE KEYS */;
INSERT INTO `courses_course` VALUES (1,'Lập trình Python cơ bản','Khóa học cung cấp kiến thức Python cơ bản cho người mới bắt đầu.',200000,1,3),(2,'Lập trình java cơ bản','Khóa học cung cấp kiến thức Python cơ bản cho người mới bắt đầu.',1500000,1,5),(3,'C++','học vui vẻ',1000,1,5);
/*!40000 ALTER TABLE `courses_course` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `courses_courseclass`
--

DROP TABLE IF EXISTS `courses_courseclass`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `courses_courseclass` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `min_students` int unsigned NOT NULL,
  `max_students` int unsigned NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `course_id` bigint NOT NULL,
  `teacher_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `courses_courseclass_course_id_31079432_fk_courses_course_id` (`course_id`),
  KEY `courses_courseclass_teacher_id_c8491b70_fk_accounts_user_id` (`teacher_id`),
  CONSTRAINT `courses_courseclass_course_id_31079432_fk_courses_course_id` FOREIGN KEY (`course_id`) REFERENCES `courses_course` (`id`),
  CONSTRAINT `courses_courseclass_teacher_id_c8491b70_fk_accounts_user_id` FOREIGN KEY (`teacher_id`) REFERENCES `accounts_user` (`id`),
  CONSTRAINT `courses_courseclass_chk_1` CHECK ((`min_students` >= 0)),
  CONSTRAINT `courses_courseclass_chk_2` CHECK ((`max_students` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `courses_courseclass`
--

LOCK TABLES `courses_courseclass` WRITE;
/*!40000 ALTER TABLE `courses_courseclass` DISABLE KEYS */;
INSERT INTO `courses_courseclass` VALUES (1,'Lớp 01',5,10,1,'2026-09-30 18:28:16.205152',3,5),(2,'Lớp 01',5,10,1,'2026-09-30 18:28:16.224836',1,3);
/*!40000 ALTER TABLE `courses_courseclass` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `courses_courseroadmap`
--

DROP TABLE IF EXISTS `courses_courseroadmap`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `courses_courseroadmap` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `description` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `order` int unsigned NOT NULL,
  `course_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `courses_courseroadmap_course_id_3994d08a_fk_courses_course_id` (`course_id`),
  CONSTRAINT `courses_courseroadmap_course_id_3994d08a_fk_courses_course_id` FOREIGN KEY (`course_id`) REFERENCES `courses_course` (`id`),
  CONSTRAINT `courses_courseroadmap_chk_1` CHECK ((`order` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `courses_courseroadmap`
--

LOCK TABLES `courses_courseroadmap` WRITE;
/*!40000 ALTER TABLE `courses_courseroadmap` DISABLE KEYS */;
INSERT INTO `courses_courseroadmap` VALUES (1,'Tháng 1: C++ căn bản','Tuần 1\r\nCài VS Code, trình biên dịch g++, cấu trúc chương trình, cout, cin, biến, kiểu dữ liệu\r\n\r\nTuần 2\r\nToán tử số học, so sánh, logic; if, else if, else, switch\r\n\r\nTuần 3\r\nVòng lặp for, while, do while; break, continue\r\n\r\nTuần 4\r\nLuyện bài tập tổng hợp: số nguyên tố, Fibonacci, giai thừa, bảng cửu chương',1,3),(2,'Tháng 2: Hàm, mảng, chuỗi','Tuần 5\r\nHàm, tham số, giá trị trả về, phạm vi biến, tham chiếu\r\n\r\nTuần 6\r\nMảng một chiều, hai chiều; tìm max/min, tính tổng\r\n\r\nTuần 7\r\nChuỗi string, xử lý ký tự, tách và nối chuỗi\r\n\r\nTuần 8\r\nCon trỏ, địa chỉ bộ nhớ, truyền tham chiếu, vector cơ bản',2,3),(3,'Tháng 3: Lập trình hướng đối tượng','Tuần 9\r\nstruct, class, object, thuộc tính và phương thức\r\n\r\nTuần 10\r\npublic, private, protected; constructor, destructor\r\n\r\nTuần 11\r\nKế thừa, ghi đè phương thức, đa hình\r\n\r\nTuần 12\r\nĐóng gói, lớp trừu tượng, tổ chức chương trình nhiều file',3,3),(4,'Tháng 4: Cấu trúc dữ liệu','Tuần 13\r\nvector, array, pair, iterator\r\n\r\nTuần 14\r\nstack, queue, deque\r\n\r\nTuần 15\r\nset, map, unordered_map\r\n\r\nTuần 16\r\nDanh sách liên kết, khái niệm cây, quản lý bộ nhớ',4,3),(5,'Tháng 5: Thuật toán','Tuần 17\r\nĐộ phức tạp Big O, tìm kiếm tuyến tính và nhị phân\r\n\r\nTuần 18\r\nBubble sort, selection sort, insertion sort, merge sort\r\n\r\nTuần 19\r\nĐệ quy, chia để trị, two pointers\r\n\r\nTuần 20\r\nBài toán tham lam, quy hoạch động nhập môn',5,3),(6,'Tháng 6: Dự án thực tế','Tuần 21\r\nPhân tích yêu cầu, thiết kế class và menu\r\n\r\nTuần 22\r\nXây dựng chức năng thêm, sửa, xóa, tìm kiếm\r\n\r\nTuần 23\r\nĐọc ghi file, xử lý lỗi, kiểm thử\r\n\r\nTuần 24\r\nHoàn thiện, viết README và đưa dự án lên GitHub',6,3);
/*!40000 ALTER TABLE `courses_courseroadmap` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `courses_schedule`
--

DROP TABLE IF EXISTS `courses_schedule`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `courses_schedule` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `day_of_week` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `start_time` time(6) NOT NULL,
  `end_time` time(6) NOT NULL,
  `room` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `note` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `class_group_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `courses_schedule_class_group_id_1a2a535f_fk_courses_c` (`class_group_id`),
  CONSTRAINT `courses_schedule_class_group_id_1a2a535f_fk_courses_c` FOREIGN KEY (`class_group_id`) REFERENCES `courses_courseclass` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `courses_schedule`
--

LOCK TABLES `courses_schedule` WRITE;
/*!40000 ALTER TABLE `courses_schedule` DISABLE KEYS */;
INSERT INTO `courses_schedule` VALUES (1,'thứ 2','16:00:00.000000','18:00:00.000000','A01','',1),(2,'Thứ 4','16:00:00.000000','18:00:00.000000','A01','',1),(3,'Thứ 3','16:00:00.000000','18:00:00.000000','A02','',2),(4,'thứ 5','16:00:00.000000','18:00:00.000000','A02','',2);
/*!40000 ALTER TABLE `courses_schedule` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `django_admin_log`
--

DROP TABLE IF EXISTS `django_admin_log`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_admin_log` (
  `id` int NOT NULL AUTO_INCREMENT,
  `action_time` datetime(6) NOT NULL,
  `object_id` longtext COLLATE utf8mb4_unicode_ci,
  `object_repr` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `action_flag` smallint unsigned NOT NULL,
  `change_message` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `content_type_id` int DEFAULT NULL,
  `user_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  KEY `django_admin_log_content_type_id_c4bce8eb_fk_django_co` (`content_type_id`),
  KEY `django_admin_log_user_id_c564eba6_fk_accounts_user_id` (`user_id`),
  CONSTRAINT `django_admin_log_content_type_id_c4bce8eb_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`),
  CONSTRAINT `django_admin_log_user_id_c564eba6_fk_accounts_user_id` FOREIGN KEY (`user_id`) REFERENCES `accounts_user` (`id`),
  CONSTRAINT `django_admin_log_chk_1` CHECK ((`action_flag` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=33 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `django_admin_log`
--

LOCK TABLES `django_admin_log` WRITE;
/*!40000 ALTER TABLE `django_admin_log` DISABLE KEYS */;
INSERT INTO `django_admin_log` VALUES (1,'2026-09-14 22:19:58.550874','4','student2',1,'[{\"added\": {}}]',6,1),(2,'2026-09-14 22:24:16.136814','4','student2',2,'[{\"changed\": {\"fields\": [\"First name\", \"Last name\", \"Email address\"]}}]',6,1),(3,'2026-09-14 22:26:06.385235','4','student2',2,'[{\"changed\": {\"fields\": [\"Active\"]}}]',6,1),(4,'2026-09-14 22:29:00.380062','4','student2',2,'[{\"changed\": {\"fields\": [\"Active\"]}}]',6,1),(5,'2026-09-15 18:59:39.740951','5','giangvien2',1,'[{\"added\": {}}]',6,1),(6,'2026-09-15 19:00:20.205718','5','giangvien2',2,'[{\"changed\": {\"fields\": [\"Role\"]}}]',6,1),(7,'2026-09-15 19:02:48.802550','5','giangvien2',2,'[{\"changed\": {\"fields\": [\"First name\", \"Last name\", \"Email address\"]}}]',6,1),(8,'2026-09-15 19:05:18.495130','5','giangvien2',2,'[{\"changed\": {\"fields\": [\"Active\"]}}]',6,1),(9,'2026-09-15 19:07:05.447295','5','giangvien2',2,'[{\"changed\": {\"fields\": [\"Active\"]}}]',6,1),(10,'2026-09-15 19:29:57.519385','1','Lập trình Python cơ bản',1,'[{\"added\": {}}]',7,1),(11,'2026-09-15 19:31:08.291099','1','Lập trình Python cơ bản',2,'[{\"changed\": {\"fields\": [\"Price\"]}}]',7,1),(12,'2026-09-15 19:33:02.439217','1','Lập trình Python cơ bản',2,'[]',7,1),(13,'2026-09-15 19:56:51.971799','1','lien1 - Lập trình Python cơ bản',1,'[{\"added\": {}}]',8,1),(14,'2026-09-15 21:00:10.518169','6','student3',1,'[{\"added\": {}}]',6,1),(15,'2026-09-15 21:00:20.225826','6','student3',2,'[]',6,1),(16,'2026-09-15 21:24:02.427145','7','student4',1,'[{\"added\": {}}]',6,1),(17,'2026-09-15 21:24:09.749500','7','student4',2,'[]',6,1),(18,'2026-09-15 21:46:31.611641','8','student5',1,'[{\"added\": {}}]',6,1),(19,'2026-09-15 21:46:38.826402','8','student5',2,'[]',6,1),(20,'2026-09-16 06:42:35.000274','1','Lập trình Python cơ bản',2,'[]',7,1),(21,'2026-09-16 06:43:07.825318','2','Lập trình java cơ bản',1,'[{\"added\": {}}]',7,1),(22,'2026-09-16 07:42:35.811615','9','giangvien3',1,'[{\"added\": {}}]',6,1),(23,'2026-09-16 07:42:45.883524','9','giangvien3',2,'[{\"changed\": {\"fields\": [\"Role\"]}}]',6,1),(24,'2026-09-28 19:39:49.162480','3','C++',1,'[{\"added\": {}}]',7,1),(25,'2026-09-30 18:48:07.994746','1','C++ - Lớp 01 - thứ 2 16:00:00-18:00:00',1,'[{\"added\": {}}]',13,1),(26,'2026-09-30 18:48:17.021240','1','C++ - Lớp 01 - thứ 2 16:00:00-18:00:00',2,'[]',13,1),(27,'2026-09-30 18:48:40.354469','2','C++ - Lớp 01 - Thứ 4 16:00:00-18:00:00',1,'[{\"added\": {}}]',13,1),(28,'2026-09-30 18:49:38.830052','3','Lập trình Python cơ bản - Lớp 01 - Thứ 3 16:00:00-18:00:00',1,'[{\"added\": {}}]',13,1),(29,'2026-09-30 18:49:59.760683','4','Lập trình Python cơ bản - Lớp 01 - thứ 5 16:00:00-18:00:00',1,'[{\"added\": {}}]',13,1),(30,'2026-10-13 20:02:12.164627','3','C++',2,'[{\"added\": {\"name\": \"giai \\u0111o\\u1ea1n \\u0111\\u00e0o t\\u1ea1o\", \"object\": \"C++ - Thang 1: C++ c\\u0103n b\\u1ea3n\"}}, {\"added\": {\"name\": \"giai \\u0111o\\u1ea1n \\u0111\\u00e0o t\\u1ea1o\", \"object\": \"C++ - Th\\u00e1ng 2: H\\u00e0m, m\\u1ea3ng, chu\\u1ed7i\"}}, {\"added\": {\"name\": \"giai \\u0111o\\u1ea1n \\u0111\\u00e0o t\\u1ea1o\", \"object\": \"C++ - Th\\u00e1ng 3: L\\u1eadp tr\\u00ecnh h\\u01b0\\u1edbng \\u0111\\u1ed1i t\\u01b0\\u1ee3ng\"}}, {\"added\": {\"name\": \"giai \\u0111o\\u1ea1n \\u0111\\u00e0o t\\u1ea1o\", \"object\": \"C++ - Th\\u00e1ng 4: C\\u1ea5u tr\\u00fac d\\u1eef li\\u1ec7u\"}}, {\"added\": {\"name\": \"giai \\u0111o\\u1ea1n \\u0111\\u00e0o t\\u1ea1o\", \"object\": \"C++ - Th\\u00e1ng 5: Thu\\u1eadt to\\u00e1n\"}}, {\"added\": {\"name\": \"giai \\u0111o\\u1ea1n \\u0111\\u00e0o t\\u1ea1o\", \"object\": \"C++ - Th\\u00e1ng 6: D\\u1ef1 \\u00e1n th\\u1ef1c t\\u1ebf\"}}]',7,1),(31,'2026-10-13 20:02:21.269657','3','C++',2,'[]',7,1),(32,'2026-10-13 20:02:58.240459','1','C++ - Tháng 1: C++ căn bản',2,'[{\"changed\": {\"fields\": [\"T\\u00ean giai \\u0111o\\u1ea1n\"]}}]',16,1);
/*!40000 ALTER TABLE `django_admin_log` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `django_content_type`
--

DROP TABLE IF EXISTS `django_content_type`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_content_type` (
  `id` int NOT NULL AUTO_INCREMENT,
  `app_label` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  `model` varchar(100) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `django_content_type_app_label_model_76bd3d3b_uniq` (`app_label`,`model`)
) ENGINE=InnoDB AUTO_INCREMENT=17 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `django_content_type`
--

LOCK TABLES `django_content_type` WRITE;
/*!40000 ALTER TABLE `django_content_type` DISABLE KEYS */;
INSERT INTO `django_content_type` VALUES (6,'accounts','user'),(1,'admin','logentry'),(3,'auth','group'),(2,'auth','permission'),(4,'contenttypes','contenttype'),(10,'core','course'),(11,'core','enrollment'),(12,'core','payment'),(7,'courses','course'),(14,'courses','courseclass'),(16,'courses','courseroadmap'),(13,'courses','schedule'),(8,'enrollments','enrollment'),(15,'notifications','notification'),(9,'payments','payment'),(5,'sessions','session');
/*!40000 ALTER TABLE `django_content_type` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `django_migrations`
--

DROP TABLE IF EXISTS `django_migrations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_migrations` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `app` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `name` varchar(255) COLLATE utf8mb4_unicode_ci NOT NULL,
  `applied` datetime(6) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=28 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `django_migrations`
--

LOCK TABLES `django_migrations` WRITE;
/*!40000 ALTER TABLE `django_migrations` DISABLE KEYS */;
INSERT INTO `django_migrations` VALUES (1,'contenttypes','0001_initial','2026-09-14 06:49:19.596910'),(2,'contenttypes','0002_remove_content_type_name','2026-09-14 06:49:19.628158'),(3,'auth','0001_initial','2026-09-14 06:49:19.737532'),(4,'auth','0002_alter_permission_name_max_length','2026-09-14 06:49:19.753158'),(5,'auth','0003_alter_user_email_max_length','2026-09-14 06:49:19.768783'),(6,'auth','0004_alter_user_username_opts','2026-09-14 06:49:19.768783'),(7,'auth','0005_alter_user_last_login_null','2026-09-14 06:49:19.768783'),(8,'auth','0006_require_contenttypes_0002','2026-09-14 06:49:19.768783'),(9,'auth','0007_alter_validators_add_error_messages','2026-09-14 06:49:19.784408'),(10,'auth','0008_alter_user_username_max_length','2026-09-14 06:49:19.784408'),(11,'auth','0009_alter_user_last_name_max_length','2026-09-14 06:49:19.784408'),(12,'auth','0010_alter_group_name_max_length','2026-09-14 06:49:19.800115'),(13,'auth','0011_update_proxy_permissions','2026-09-14 06:49:19.800115'),(14,'auth','0012_alter_user_first_name_max_length','2026-09-14 06:49:19.815664'),(15,'accounts','0001_initial','2026-09-14 06:49:19.925032'),(16,'admin','0001_initial','2026-09-14 06:49:19.987533'),(17,'admin','0002_logentry_remove_auto_add','2026-09-14 06:49:19.987533'),(18,'admin','0003_logentry_add_action_flag_choices','2026-09-14 06:49:20.003158'),(19,'sessions','0001_initial','2026-09-14 06:49:20.018784'),(20,'courses','0001_initial','2026-09-15 19:24:01.956188'),(21,'enrollments','0001_initial','2026-09-15 19:53:02.172212'),(22,'payments','0001_initial','2026-09-15 21:13:34.022573'),(23,'core','0001_initial','2026-09-22 03:05:26.994687'),(24,'courses','0002_courseclass_schedule','2026-09-29 19:33:41.355904'),(25,'enrollments','0002_enrollment_class_group','2026-09-29 19:33:41.406394'),(26,'notifications','0001_initial','2026-10-08 19:18:43.587064'),(27,'courses','0003_alter_course_options_alter_courseclass_options_and_more','2026-10-13 19:53:29.360522');
/*!40000 ALTER TABLE `django_migrations` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `django_session`
--

DROP TABLE IF EXISTS `django_session`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `django_session` (
  `session_key` varchar(40) COLLATE utf8mb4_unicode_ci NOT NULL,
  `session_data` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `expire_date` datetime(6) NOT NULL,
  PRIMARY KEY (`session_key`),
  KEY `django_session_expire_date_a5c62663` (`expire_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `django_session`
--

LOCK TABLES `django_session` WRITE;
/*!40000 ALTER TABLE `django_session` DISABLE KEYS */;
INSERT INTO `django_session` VALUES ('7sebi57jtdqdbf6tokvjp5elm29h8mwt','.eJxVjEEOwiAQRe_C2pDA1AFcuvcMZGCmUjWQlHbVeHdt0oVu_3vvbyrSupS4dpnjxOqijDr9bonyU-oO-EH13nRudZmnpHdFH7TrW2N5XQ_376BQL9_aIgMgY_JnBAgg45g8CSZgcg6AEQP7IadA7MnQwCRewAVrHbIz6v0B6lw4HQ:1x8suT:Y3cNKplNgvKZI0gdWNagAYeHsZr07IS6N3W9OjZvEyg','2026-10-06 05:19:17.757601'),('gowxz9jzabzs736wxwcm9ovopy8yz4p8','.eJxVjEEOwiAQRe_C2pDA1AFcuvcMZGCmUjWQlHbVeHdt0oVu_3vvbyrSupS4dpnjxOqijDr9bonyU-oO-EH13nRudZmnpHdFH7TrW2N5XQ_376BQL9_aIgMgY_JnBAgg45g8CSZgcg6AEQP7IadA7MnQwCRewAVrHbIz6v0B6lw4HQ:1xGi8j:6L4I164TcfhSiX9pS2v8cNmhMJO0MjuL8HvDDo35acM','2026-10-27 19:26:21.966417');
/*!40000 ALTER TABLE `django_session` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `enrollments_enrollment`
--

DROP TABLE IF EXISTS `enrollments_enrollment`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `enrollments_enrollment` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `enrolled_at` datetime(6) NOT NULL,
  `course_id` bigint NOT NULL,
  `student_id` bigint NOT NULL,
  `class_group_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `unique_student_course` (`student_id`,`course_id`),
  KEY `enrollments_enrollment_course_id_c54c9325_fk_courses_course_id` (`course_id`),
  KEY `enrollments_enrollme_class_group_id_0c3eeb35_fk_courses_c` (`class_group_id`),
  CONSTRAINT `enrollments_enrollme_class_group_id_0c3eeb35_fk_courses_c` FOREIGN KEY (`class_group_id`) REFERENCES `courses_courseclass` (`id`),
  CONSTRAINT `enrollments_enrollment_course_id_c54c9325_fk_courses_course_id` FOREIGN KEY (`course_id`) REFERENCES `courses_course` (`id`),
  CONSTRAINT `enrollments_enrollment_student_id_92696b89_fk_accounts_user_id` FOREIGN KEY (`student_id`) REFERENCES `accounts_user` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=13 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `enrollments_enrollment`
--

LOCK TABLES `enrollments_enrollment` WRITE;
/*!40000 ALTER TABLE `enrollments_enrollment` DISABLE KEYS */;
INSERT INTO `enrollments_enrollment` VALUES (1,'2026-09-15 19:56:51.971799',1,2,NULL),(2,'2026-09-15 20:29:49.091653',1,4,2),(3,'2026-09-15 21:00:56.596151',1,6,NULL),(4,'2026-09-15 21:25:26.918989',1,7,NULL),(5,'2026-09-15 21:47:08.214135',1,8,NULL),(6,'2026-09-22 03:32:26.643996',2,2,NULL),(7,'2026-09-24 18:32:40.018349',2,6,NULL),(8,'2026-09-28 19:32:32.957866',2,7,NULL),(9,'2026-09-28 19:34:43.974060',2,8,NULL),(10,'2026-09-28 19:40:20.251137',3,2,1),(11,'2026-09-29 05:31:30.953654',3,4,NULL),(12,'2026-09-29 05:50:28.903916',2,4,NULL);
/*!40000 ALTER TABLE `enrollments_enrollment` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `notifications_notification`
--

DROP TABLE IF EXISTS `notifications_notification`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `notifications_notification` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `title` varchar(200) COLLATE utf8mb4_unicode_ci NOT NULL,
  `message` longtext COLLATE utf8mb4_unicode_ci NOT NULL,
  `is_read` tinyint(1) NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `class_group_id` bigint DEFAULT NULL,
  `recipient_id` bigint NOT NULL,
  `sender_id` bigint DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `notifications_notifi_class_group_id_ad139bc5_fk_courses_c` (`class_group_id`),
  KEY `notifications_notifi_recipient_id_d055f3f0_fk_accounts_` (`recipient_id`),
  KEY `notifications_notifi_sender_id_feea9ca3_fk_accounts_` (`sender_id`),
  CONSTRAINT `notifications_notifi_class_group_id_ad139bc5_fk_courses_c` FOREIGN KEY (`class_group_id`) REFERENCES `courses_courseclass` (`id`),
  CONSTRAINT `notifications_notifi_recipient_id_d055f3f0_fk_accounts_` FOREIGN KEY (`recipient_id`) REFERENCES `accounts_user` (`id`),
  CONSTRAINT `notifications_notifi_sender_id_feea9ca3_fk_accounts_` FOREIGN KEY (`sender_id`) REFERENCES `accounts_user` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `notifications_notification`
--

LOCK TABLES `notifications_notification` WRITE;
/*!40000 ALTER TABLE `notifications_notification` DISABLE KEYS */;
INSERT INTO `notifications_notification` VALUES (1,'Thông báo thời khóa biểu','Thời khóa biểu lớp Lớp 01\nKhóa học: Lập trình Python cơ bản\n\nThứ 3: 16:00 - 18:00 | Phòng: A02\nthứ 5: 16:00 - 18:00 | Phòng: A02',0,'2026-10-08 19:50:20.925352',2,4,3),(2,'Thông báo thời khóa biểu','Thời khóa biểu lớp Lớp 01\nKhóa học: Lập trình Python cơ bản\n\nThứ 3: 16:00 - 18:00 | Phòng: A02\nthứ 5: 16:00 - 18:00 | Phòng: A02',0,'2026-10-08 19:50:25.437696',2,4,3),(3,'Thông báo thời khóa biểu','Thời khóa biểu lớp Lớp 01\nKhóa học: Lập trình Python cơ bản\n\nThứ 3: 16:00 - 18:00 | Phòng: A02\nthứ 5: 16:00 - 18:00 | Phòng: A02',0,'2026-10-08 19:50:38.389785',2,4,3),(4,'Thông báo thời khóa biểu','Thời khóa biểu lớp Lớp 01\nKhóa học: Lập trình Python cơ bản\n\nThứ 3: 16:00 - 18:00 | Phòng: A02\nthứ 5: 16:00 - 18:00 | Phòng: A02',0,'2026-10-08 20:01:37.319119',2,4,3),(5,'Thông báo thời khóa biểu','Thời khóa biểu lớp Lớp 01\nKhóa học: Lập trình Python cơ bản\n\nThứ 3: 16:00 - 18:00 | Phòng: A02\nthứ 5: 16:00 - 18:00 | Phòng: A02',1,'2026-10-08 20:06:04.667320',2,4,3);
/*!40000 ALTER TABLE `notifications_notification` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `payments_payment`
--

DROP TABLE IF EXISTS `payments_payment`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `payments_payment` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `amount` decimal(12,0) NOT NULL,
  `status` varchar(20) COLLATE utf8mb4_unicode_ci NOT NULL,
  `created_at` datetime(6) NOT NULL,
  `paid_at` datetime(6) DEFAULT NULL,
  `course_id` bigint NOT NULL,
  `enrollment_id` bigint NOT NULL,
  `student_id` bigint NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `enrollment_id` (`enrollment_id`),
  KEY `payments_payment_course_id_379d3465_fk_courses_course_id` (`course_id`),
  KEY `payments_payment_student_id_b5fab56a_fk_accounts_user_id` (`student_id`),
  CONSTRAINT `payments_payment_course_id_379d3465_fk_courses_course_id` FOREIGN KEY (`course_id`) REFERENCES `courses_course` (`id`),
  CONSTRAINT `payments_payment_enrollment_id_70d4c444_fk_enrollmen` FOREIGN KEY (`enrollment_id`) REFERENCES `enrollments_enrollment` (`id`),
  CONSTRAINT `payments_payment_student_id_b5fab56a_fk_accounts_user_id` FOREIGN KEY (`student_id`) REFERENCES `accounts_user` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `payments_payment`
--

LOCK TABLES `payments_payment` WRITE;
/*!40000 ALTER TABLE `payments_payment` DISABLE KEYS */;
INSERT INTO `payments_payment` VALUES (1,200000,'pending','2026-09-15 21:25:26.922107',NULL,1,4,7),(2,200000,'pending','2026-09-15 21:47:08.216089',NULL,1,5,8),(3,1500000,'pending','2026-09-22 03:32:26.647477',NULL,2,6,2),(4,1500000,'pending','2026-09-24 18:32:40.030812',NULL,2,7,6),(5,1500000,'pending','2026-09-28 19:32:32.957866',NULL,2,8,7),(6,1500000,'pending','2026-09-28 19:34:43.974060',NULL,2,9,8),(7,1000,'paid','2026-09-28 19:40:20.251137','2026-09-28 20:09:15.517118',3,10,2),(8,1000,'pending','2026-09-29 05:31:30.953654',NULL,3,11,4),(9,200000,'paid','2026-09-29 05:43:02.812754','2026-09-29 05:43:06.726381',1,2,4),(10,1500000,'pending','2026-09-29 05:50:28.912013',NULL,2,12,4);
/*!40000 ALTER TABLE `payments_payment` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-10-14  3:27:07
