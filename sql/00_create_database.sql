/*
    00_create_database.sql
    ----------------------
    作用：
    1. 如果课程设计数据库不存在，则创建数据库；
    2. 把当前上下文切换到项目数据库，供后续脚本继续执行。
*/

IF DB_ID(N'FastFoodOrderDB') IS NULL
BEGIN
    CREATE DATABASE FastFoodOrderDB;
END
GO

USE FastFoodOrderDB;
GO
